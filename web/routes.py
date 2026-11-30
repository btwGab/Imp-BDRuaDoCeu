"""Rotas HTTP (camada de interface): recebem os dados da tela, validam e chamam as funções de database/.

Nenhum SQL é escrito aqui; todo acesso ao banco passa pelos arquivos da pasta database/.
"""

from __future__ import annotations

import base64
import datetime
import decimal
import io
import os
from typing import Any, Dict, List, Optional, Tuple

from flask import Blueprint, Response, jsonify, render_template, request, send_file

from database.conexao_factory import conexao_factory
from database.enums import ENUMS
from database.erros import formatar_erro_pg
from database import criancas as db_criancas
from database import despesas as db_despesas
from database import doacoes as db_doacoes
from database import eventos as db_eventos
from database import frentes as db_frentes
from database import produtos as db_produtos
from database import relatorios as db_relatorios
from database import repasses as db_repasses
from database import voluntarios as db_voluntarios

bp = Blueprint("web", __name__)

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# =====================================================================
# Helpers de parsing, validação e detecção de arquivos BYTEA
# =====================================================================

def _str_or_none(val: Any) -> Optional[str]:
    if val is None:
        return None
    s = str(val).strip()
    return s if s else None


def _int_or_none(val: Any, campo: str = "campo") -> Optional[int]:
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(str(val).strip())
    except (ValueError, TypeError) as exc:
        raise ValueError(f"O campo '{campo}' deve ser um número inteiro.") from exc


def _decimal_or_none(val: Any, campo: str = "valor") -> Optional[decimal.Decimal]:
    if val is None or str(val).strip() == "":
        return None
    s = str(val).strip().replace("R$", "").strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return decimal.Decimal(s)
    except decimal.InvalidOperation as exc:
        raise ValueError(f"O campo '{campo}' contém um valor numérico inválido.") from exc


def _parse_date(val: Any) -> Optional[datetime.date]:
    s = _str_or_none(val)
    if not s:
        return None
    try:
        return datetime.date.fromisoformat(s[:10])
    except ValueError as exc:
        raise ValueError(f"Data inválida: '{s}'.") from exc


def _parse_datetime(val: Any) -> Optional[datetime.datetime]:
    s = _str_or_none(val)
    if not s:
        return None
    try:
        return datetime.datetime.fromisoformat(s.replace(" ", "T")[:19])
    except ValueError as exc:
        raise ValueError(f"Data/hora inválida: '{s}'.") from exc


def _parse_time(val: Any) -> Optional[datetime.time]:
    s = _str_or_none(val)
    if not s:
        return None
    try:
        parts = s.split(":")
        return datetime.time(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)
    except (ValueError, IndexError) as exc:
        raise ValueError(f"Horário inválido: '{s}'.") from exc


def _decode_base64_file(b64: Optional[str]) -> Optional[bytes]:
    if not b64:
        return None
    if "," in b64 and b64.startswith("data:"):
        b64 = b64.split(",", 1)[1]
    return base64.b64decode(b64)


def _detectar_mime_e_ext(raw: bytes) -> Tuple[str, str]:
    if raw.startswith(b"%PDF"):
        return "application/pdf", ".pdf"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", ".png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", ".jpg"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return "image/gif", ".gif"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return "application/octet-stream", ".bin"


def _parse_pessoa(data: Dict[str, Any]) -> Dict[str, Any]:
    cpf = _str_or_none(data.get("cpf"))
    nome = _str_or_none(data.get("nome"))
    if not nome:
        raise ValueError("Informe o Nome completo.")
    if not cpf:
        raise ValueError("Informe o CPF.")
    sexo = _str_or_none(data.get("sexo"))
    if sexo:
        sexo = sexo.upper()[:1]
        if sexo not in ("F", "M"):
            sexo = None
    return {
        "cpf": cpf,
        "nome": nome,
        "data_nascimento": _parse_date(data.get("data_nascimento")),
        "sexo": sexo,
        "rua": _str_or_none(data.get("rua")),
        "numero": _int_or_none(data.get("numero"), "Número"),
        "bairro": _str_or_none(data.get("bairro")),
        "cidade": _str_or_none(data.get("cidade")),
        "estado": _str_or_none(data.get("estado")),
        "cep": _str_or_none(data.get("cep")),
    }


def _erro_json(exc: Exception, status: int = 400) -> Tuple[Response, int]:
    return jsonify({"ok": False, "error": formatar_erro_pg(exc)}), status


def _custom_logo_path() -> Optional[str]:
    for nome in ("logo.png", "logo_rua_do_ceu.png", "rua_do_ceu.png", "logo.svg"):
        caminho = os.path.join(_RAIZ, nome)
        if os.path.isfile(caminho):
            return caminho
    return None


# =====================================================================
# Página Principal & Assets Customizados
# =====================================================================

@bp.route("/")
def index() -> str:
    return render_template("index.html", has_custom_logo=_custom_logo_path() is not None)


@bp.route("/custom-logo")
def custom_logo() -> Response:
    caminho = _custom_logo_path()
    if not caminho:
        return Response(status=404)
    return send_file(caminho)


# =====================================================================
# Status de Conexão, Reconexão e Metadados (ENUMs + Contadores)
# =====================================================================

@bp.route("/api/status", methods=["GET"])
def api_status():
    """Informa à tela se já há uma URL conectada e se o banco está acessível."""
    if not conexao_factory.configurada:
        return jsonify(
            {
                "ok": True,
                "conectado": False,
                "dbname": "",
                "host": "",
                "ultimo_erro": "",
                "enums": {},
            }
        )

    try:
        conexao_factory.testar_conexao()
        conectado, erro = True, ""
    except Exception as exc:
        conectado, erro = False, formatar_erro_pg(exc)
    return jsonify(
        {
            "ok": True,
            "conectado": conectado,
            "dbname": conexao_factory.dbname if conectado else "",
            "host": conexao_factory.host if conectado else "",
            "ultimo_erro": erro,
            "enums": ENUMS if conectado else {},
        }
    )


@bp.route("/api/conectar", methods=["POST"])
@bp.route("/api/reconectar", methods=["POST"])
def api_conectar():
    """Recebe a URL completa do PostgreSQL (Aiven), testa a conexão e ativa a sessão."""
    try:
        body = request.get_json(silent=True) or {}
        url = body.get("url")
        if url is not None:
            conexao_factory.definir_url(url)
        else:
            conexao_factory.testar_conexao()
        return api_status()
    except ValueError as exc:
        return _erro_json(exc, 400)
    except Exception as exc:
        return _erro_json(exc, 503)


@bp.route("/api/desconectar", methods=["POST"])
def api_desconectar():
    """Remove a URL da memória para encerrar ou trocar a conexão atual."""
    conexao_factory.limpar_url()
    return jsonify({"ok": True, "conectado": False})


@bp.route("/api/resumo", methods=["GET"])
def api_resumo():
    """Retorna contagens rápidas para badges informativos no menu principal."""
    try:
        counts = db_relatorios.contar_registros()
        counts["relatorios"] = len(db_relatorios.carregar_consultas_salvas())
        return jsonify({"ok": True, "counts": counts})
    except Exception as exc:
        return _erro_json(exc, 500)


# =====================================================================
# FRENTES, RELAÇÕES, CATEGORIAS DE DESPESA E IMAGENS
# =====================================================================

@bp.route("/api/frentes", methods=["GET"])
def api_listar_frentes():
    try:
        return jsonify({"ok": True, "items": db_frentes.listar_frentes()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/frentes", methods=["POST"])
def api_criar_frente():
    try:
        body = request.get_json(force=True)
        nome = _str_or_none(body.get("nome"))
        if not nome:
            raise ValueError("Informe o nome da frente.")
        dados = {
            "nome": nome,
            "cidade": _str_or_none(body.get("cidade")),
            "estado": _str_or_none(body.get("estado")),
            "bairro": _str_or_none(body.get("bairro")),
            "agencia": _str_or_none(body.get("agencia")),
            "numero_conta": _str_or_none(body.get("numero_conta")),
            "nome_banco": _str_or_none(body.get("nome_banco")),
        }
        novo_id = db_frentes.criar_frente(dados)
        return jsonify({"ok": True, "id": novo_id})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/frentes/<int:id_frente>", methods=["PUT"])
def api_atualizar_frente(id_frente: int):
    try:
        body = request.get_json(force=True)
        nome = _str_or_none(body.get("nome"))
        if not nome:
            raise ValueError("Informe o nome da frente.")
        dados = {
            "nome": nome,
            "cidade": _str_or_none(body.get("cidade")),
            "estado": _str_or_none(body.get("estado")),
            "bairro": _str_or_none(body.get("bairro")),
            "agencia": _str_or_none(body.get("agencia")),
            "numero_conta": _str_or_none(body.get("numero_conta")),
            "nome_banco": _str_or_none(body.get("nome_banco")),
        }
        db_frentes.atualizar_frente(id_frente, dados)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/frentes/<int:id_frente>", methods=["DELETE"])
def api_excluir_frente(id_frente: int):
    try:
        db_frentes.excluir_frente(id_frente)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# --- Relações Familiares ---

@bp.route("/api/relacoes", methods=["GET"])
def api_listar_relacoes():
    try:
        return jsonify({"ok": True, "items": db_frentes.listar_relacoes()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/relacoes", methods=["POST"])
def api_criar_relacao():
    try:
        body = request.get_json(force=True)
        tipo = _str_or_none(body.get("tipo_relacao"))
        if not tipo:
            raise ValueError("Informe o nome da relação familiar (ex: Mãe, Pai, Avó).")
        novo_id = db_frentes.criar_relacao(tipo)
        return jsonify({"ok": True, "id": novo_id})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/relacoes/<int:id_rel>", methods=["PUT"])
def api_atualizar_relacao(id_rel: int):
    try:
        body = request.get_json(force=True)
        tipo = _str_or_none(body.get("tipo_relacao"))
        if not tipo:
            raise ValueError("Informe o nome da relação familiar.")
        db_frentes.atualizar_relacao(id_rel, tipo)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/relacoes/<int:id_rel>", methods=["DELETE"])
def api_excluir_relacao(id_rel: int):
    try:
        db_frentes.excluir_relacao(id_rel)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# --- Categorias de Despesa ---

@bp.route("/api/categorias-despesa", methods=["GET"])
def api_listar_categorias():
    try:
        return jsonify({"ok": True, "items": db_frentes.listar_categorias_despesa()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/categorias-despesa", methods=["POST"])
def api_criar_categoria():
    try:
        body = request.get_json(force=True)
        cat = _str_or_none(body.get("categoria"))
        if not cat:
            raise ValueError("Informe o nome da categoria de despesa.")
        novo_id = db_frentes.criar_categoria_despesa(cat)
        return jsonify({"ok": True, "id": novo_id})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/categorias-despesa/<int:id_cat>", methods=["PUT"])
def api_atualizar_categoria(id_cat: int):
    try:
        body = request.get_json(force=True)
        cat = _str_or_none(body.get("categoria"))
        if not cat:
            raise ValueError("Informe o nome da categoria de despesa.")
        db_frentes.atualizar_categoria_despesa(id_cat, cat)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/categorias-despesa/<int:id_cat>", methods=["DELETE"])
def api_excluir_categoria(id_cat: int):
    try:
        db_frentes.excluir_categoria_despesa(id_cat)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# --- Imagens (Eventos) ---

@bp.route("/api/imagens", methods=["GET"])
def api_listar_imagens():
    try:
        return jsonify({"ok": True, "items": db_frentes.listar_imagens()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/imagens", methods=["POST"])
def api_criar_imagem():
    try:
        if "file" in request.files:
            raw = request.files["file"].read()
        else:
            body = request.get_json(force=True)
            raw = _decode_base64_file(body.get("arquivo_base64")) or b""
        if not raw:
            raise ValueError("Selecione uma imagem válida.")
        novo_id = db_frentes.criar_imagem(raw)
        return jsonify({"ok": True, "id": novo_id, "tamanho_bytes": len(raw)})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/imagens/<int:id_imagem>", methods=["GET"])
def api_baixar_imagem(id_imagem: int):
    raw = db_frentes.buscar_imagem_bytes(id_imagem)
    if not raw:
        return Response("Imagem não encontrada.", status=404)
    mime, ext = _detectar_mime_e_ext(raw)
    download = request.args.get("download") == "1"
    return send_file(
        io.BytesIO(raw),
        mimetype=mime,
        as_attachment=download,
        download_name=f"imagem_evento_{id_imagem}{ext}",
    )


# =====================================================================
# CRIANÇAS E MEMBROS FAMILIARES
# =====================================================================

@bp.route("/api/criancas", methods=["GET"])
def api_listar_criancas():
    try:
        return jsonify({"ok": True, "items": db_criancas.listar_criancas()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/criancas/<path:cpf>/familia", methods=["GET"])
def api_familia_crianca(cpf: str):
    try:
        return jsonify({"ok": True, "items": db_criancas.listar_familia_da_crianca(cpf)})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/criancas", methods=["POST"])
def api_salvar_crianca():
    try:
        body = request.get_json(force=True)
        editando = bool(body.get("editando", False))
        dados_pessoa = _parse_pessoa(body.get("pessoa") or {})
        raw_c = body.get("crianca") or {}
        id_frente = _int_or_none(raw_c.get("id_frente"), "Frente")
        if id_frente is None:
            raise ValueError("Selecione uma Frente para a criança.")

        dados_crianca = {
            "grau_escolaridade": _str_or_none(raw_c.get("grau_escolaridade")),
            "naturalidade": _str_or_none(raw_c.get("naturalidade")),
            "restricao_alimentar": _str_or_none(raw_c.get("restricao_alimentar")),
            "tam_cima": _str_or_none(raw_c.get("tam_cima")),
            "tam_baixo": _int_or_none(raw_c.get("tam_baixo"), "Tamanho de baixo"),
            "tam_calcado": _int_or_none(raw_c.get("tam_calcado"), "Tamanho do calçado"),
            "escola": _str_or_none(raw_c.get("escola")),
            "deficiencia_fisica_intelectual": _str_or_none(
                raw_c.get("deficiencia_fisica_intelectual")
            ),
            "programa_governamental": _str_or_none(raw_c.get("programa_governamental")),
            "id_frente": id_frente,
        }

        familiares_out: List[Dict[str, Any]] = []
        cpfs_usados = set()
        for idx, fam in enumerate(body.get("familiares") or [], start=1):
            relacao = _int_or_none(fam.get("relacao"), f"Relação do familiar #{idx}")
            if relacao is None:
                raise ValueError(f"Familiar #{idx}: selecione a relação familiar.")
            modo = fam.get("modo", "existente")
            if modo == "novo":
                p_mf = _parse_pessoa(fam.get("pessoa") or {})
                if fam.get("usar_mesmo_endereco"):
                    for campo_end in ("rua", "numero", "bairro", "cidade", "estado", "cep"):
                        p_mf[campo_end] = dados_pessoa.get(campo_end)
                if p_mf["cpf"] == dados_pessoa["cpf"]:
                    raise ValueError(f"Familiar #{idx}: o CPF do familiar não pode ser igual ao da criança.")
                if p_mf["cpf"] in cpfs_usados:
                    raise ValueError(f"Familiar #{idx}: CPF duplicado na lista.")
                cpfs_usados.add(p_mf["cpf"])
                raw_mf = fam.get("membro") or {}
                familiares_out.append(
                    {
                        "modo": "novo",
                        "pessoa": p_mf,
                        "membro": {
                            "telefone": _str_or_none(raw_mf.get("telefone")),
                            "e_mail": _str_or_none(raw_mf.get("e_mail")),
                            "profissao": _str_or_none(raw_mf.get("profissao")),
                            "escolaridade": _str_or_none(raw_mf.get("escolaridade")),
                        },
                        "relacao": relacao,
                        "responsavel": bool(fam.get("responsavel", False)),
                    }
                )
            else:
                cpf_mf = _str_or_none(fam.get("cpf_membrofamiliar"))
                if not cpf_mf:
                    raise ValueError(f"Familiar #{idx}: selecione um membro familiar existente.")
                if cpf_mf in cpfs_usados:
                    raise ValueError(f"Familiar #{idx}: este familiar já foi adicionado.")
                cpfs_usados.add(cpf_mf)
                familiares_out.append(
                    {
                        "modo": "existente",
                        "cpf_membrofamiliar": cpf_mf,
                        "relacao": relacao,
                        "responsavel": bool(fam.get("responsavel", False)),
                    }
                )

        db_criancas.salvar_crianca(dados_pessoa, dados_crianca, familiares_out, editando=editando)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/criancas/<path:cpf>", methods=["DELETE"])
def api_excluir_crianca(cpf: str):
    try:
        db_criancas.excluir_crianca(cpf)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# --- Membros Familiares ---

@bp.route("/api/membros-familiares", methods=["GET"])
def api_listar_membros():
    try:
        return jsonify({"ok": True, "items": db_criancas.listar_membros_familiares()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/membros-familiares/<path:cpf>/criancas", methods=["GET"])
def api_criancas_do_membro(cpf: str):
    try:
        return jsonify({"ok": True, "items": db_criancas.listar_criancas_do_membro(cpf)})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/membros-familiares", methods=["POST"])
def api_salvar_membro():
    try:
        body = request.get_json(force=True)
        editando = bool(body.get("editando", False))
        dados_pessoa = _parse_pessoa(body.get("pessoa") or {})
        raw_mf = body.get("membro") or {}
        dados_membro = {
            "telefone": _str_or_none(raw_mf.get("telefone")),
            "e_mail": _str_or_none(raw_mf.get("e_mail")),
            "profissao": _str_or_none(raw_mf.get("profissao")),
            "escolaridade": _str_or_none(raw_mf.get("escolaridade")),
        }

        vinculos: List[Dict[str, Any]] = []
        cpfs_usados = set()
        for idx, v in enumerate(body.get("criancas") or [], start=1):
            cpf_c = _str_or_none(v.get("cpf_crianca"))
            rel = _int_or_none(v.get("relacao"), f"Relação #{idx}")
            if not cpf_c:
                raise ValueError(f"Vínculo #{idx}: selecione uma criança.")
            if rel is None:
                raise ValueError(f"Vínculo #{idx}: selecione a relação.")
            if cpf_c in cpfs_usados:
                raise ValueError(f"Vínculo #{idx}: criança duplicada.")
            cpfs_usados.add(cpf_c)
            vinculos.append(
                {
                    "cpf_crianca": cpf_c,
                    "relacao": rel,
                    "responsavel": bool(v.get("responsavel", False)),
                }
            )

        db_criancas.salvar_membro_familiar(dados_pessoa, dados_membro, vinculos, editando=editando)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/membros-familiares/<path:cpf>", methods=["DELETE"])
def api_excluir_membro(cpf: str):
    try:
        db_criancas.excluir_membro_familiar(cpf)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# VOLUNTÁRIOS E DISPONIBILIDADES
# =====================================================================

@bp.route("/api/voluntarios", methods=["GET"])
def api_listar_voluntarios():
    try:
        return jsonify({"ok": True, "items": db_voluntarios.listar_voluntarios()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/voluntarios/<path:cpf>/arquivo", methods=["GET"])
def api_baixar_arquivo_voluntario(cpf: str):
    raw = db_voluntarios.buscar_arquivo_voluntario(cpf)
    if not raw:
        return Response("Arquivo não encontrado.", status=404)
    mime, ext = _detectar_mime_e_ext(raw)
    return send_file(
        io.BytesIO(raw),
        mimetype=mime,
        as_attachment=True,
        download_name=f"comprovante_voluntario_{cpf}{ext}",
    )


@bp.route("/api/voluntarios", methods=["POST"])
def api_salvar_voluntario():
    try:
        body = request.get_json(force=True)
        editando = bool(body.get("editando", False))
        dados_pessoa = _parse_pessoa(body.get("pessoa") or {})
        raw_v = body.get("voluntario") or {}
        id_frente = _int_or_none(raw_v.get("id_frente"), "Frente")
        if id_frente is None:
            raise ValueError("Selecione uma Frente para o voluntário.")

        alterar_arquivo = bool(raw_v.get("alterar_arquivo", not editando))
        arquivo_bytes = None
        if alterar_arquivo and raw_v.get("arquivo_base64"):
            arquivo_bytes = _decode_base64_file(raw_v.get("arquivo_base64"))

        dados_vol = {
            "e_mail": _str_or_none(raw_v.get("e_mail")),
            "telefone": _str_or_none(raw_v.get("telefone")),
            "lider": bool(raw_v.get("lider", False)),
            "status_aprovacao": _str_or_none(raw_v.get("status_aprovacao")) or "Aguardando aprovação",
            "data_emissao": _parse_date(raw_v.get("data_emissao")),
            "id_frente": id_frente,
            "arquivo": arquivo_bytes,
            "alterar_arquivo": alterar_arquivo,
        }
        db_voluntarios.salvar_voluntario(dados_pessoa, dados_vol, editando=editando)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/voluntarios/<path:cpf>", methods=["DELETE"])
def api_excluir_voluntario(cpf: str):
    try:
        db_voluntarios.excluir_voluntario(cpf)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# --- Disponibilidades ---

@bp.route("/api/disponibilidades", methods=["GET"])
def api_listar_disponibilidades():
    try:
        return jsonify({"ok": True, "items": db_voluntarios.listar_disponibilidades()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/disponibilidades", methods=["POST"])
def api_criar_disponibilidade():
    try:
        body = request.get_json(force=True)
        cpf_pessoa = _str_or_none(body.get("cpf_pessoa"))
        dia = _str_or_none(body.get("dia_semana"))
        hora_i = _parse_time(body.get("hora_i"))
        hora_f = _parse_time(body.get("hora_f"))
        if not cpf_pessoa:
            raise ValueError("Selecione um voluntário.")
        if not dia:
            raise ValueError("Selecione o dia da semana.")
        if not hora_i or not hora_f:
            raise ValueError("Informe os horários de início e fim.")
        if hora_f <= hora_i:
            raise ValueError("O horário de término deve ser posterior ao de início.")
        novo_id = db_voluntarios.criar_disponibilidade(
            {"cpf_pessoa": cpf_pessoa, "dia_semana": dia, "hora_i": hora_i, "hora_f": hora_f}
        )
        return jsonify({"ok": True, "id": novo_id})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/disponibilidades/<int:id_disp>", methods=["PUT"])
def api_atualizar_disponibilidade(id_disp: int):
    try:
        body = request.get_json(force=True)
        cpf_pessoa = _str_or_none(body.get("cpf_pessoa"))
        dia = _str_or_none(body.get("dia_semana"))
        hora_i = _parse_time(body.get("hora_i"))
        hora_f = _parse_time(body.get("hora_f"))
        if not cpf_pessoa or not dia or not hora_i or not hora_f:
            raise ValueError("Preencha todos os campos da disponibilidade.")
        if hora_f <= hora_i:
            raise ValueError("O horário de término deve ser posterior ao de início.")
        db_voluntarios.atualizar_disponibilidade(
            id_disp,
            {"cpf_pessoa": cpf_pessoa, "dia_semana": dia, "hora_i": hora_i, "hora_f": hora_f},
        )
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/disponibilidades/<int:id_disp>", methods=["DELETE"])
def api_excluir_disponibilidade(id_disp: int):
    try:
        db_voluntarios.excluir_disponibilidade(id_disp)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# PRODUTOS E ESPECIALIZAÇÕES
# =====================================================================

@bp.route("/api/produtos", methods=["GET"])
def api_listar_produtos():
    try:
        exclude_repasse = request.args.get("exclude_repasse_id", type=int)
        return jsonify(
            {"ok": True, "items": db_produtos.listar_produtos_com_saldo(exclude_repasse)}
        )
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/produtos", methods=["POST"])
def api_salvar_produto():
    try:
        body = request.get_json(force=True)
        id_produto = _int_or_none(body.get("id"), "ID")
        descricao = _str_or_none(body.get("descricao"))
        if not descricao:
            raise ValueError("Informe a descrição do produto.")
        qtd_estoque = _int_or_none(body.get("qtd_estoque", 0), "Estoque base") or 0
        if qtd_estoque < 0:
            raise ValueError("O estoque base não pode ser negativo.")
        tipo = (_str_or_none(body.get("tipo_produto")) or "Outro").strip()

        if tipo == "Alimento":
            pid = db_produtos.salvar_alimento(
                {
                    "descricao": descricao,
                    "qtd_estoque": qtd_estoque,
                    "unidade_medida": _str_or_none(body.get("unidade_medida")),
                    "qtd_unitaria": _int_or_none(body.get("qtd_unitaria"), "Qtd. unitária"),
                },
                id_produto=id_produto,
            )
        elif tipo == "Vestuario":
            genero = _str_or_none(body.get("genero"))
            if genero:
                genero = genero.upper()[:1]
            pid = db_produtos.salvar_vestuario(
                {
                    "descricao": descricao,
                    "qtd_estoque": qtd_estoque,
                    "tamanho": _str_or_none(body.get("tamanho")),
                    "genero": genero,
                },
                id_produto=id_produto,
            )
        elif tipo == "Brinquedo":
            pid = db_produtos.salvar_brinquedo(
                {
                    "descricao": descricao,
                    "qtd_estoque": qtd_estoque,
                    "faixa_etaria": _str_or_none(body.get("faixa_etaria")),
                },
                id_produto=id_produto,
            )
        elif tipo == "Limpeza":
            pid = db_produtos.salvar_limpeza(
                {
                    "descricao": descricao,
                    "qtd_estoque": qtd_estoque,
                    "unidade_medida": _str_or_none(body.get("unidade_medida")),
                    "qtd_unitaria": _int_or_none(body.get("qtd_unitaria"), "Qtd. unitária"),
                },
                id_produto=id_produto,
            )
        else:
            pid = db_produtos.salvar_produto_outro(descricao, qtd_estoque, id_produto=id_produto)

        return jsonify({"ok": True, "id": pid})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/produtos/<int:id_produto>", methods=["DELETE"])
def api_excluir_produto(id_produto: int):
    try:
        db_produtos.excluir_produto(id_produto)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# DOAÇÕES
# =====================================================================

@bp.route("/api/doacoes", methods=["GET"])
def api_listar_doacoes():
    try:
        return jsonify({"ok": True, "items": db_doacoes.listar_doacoes()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/doacoes/<int:id_doacao>/itens", methods=["GET"])
def api_itens_doacao(id_doacao: int):
    try:
        return jsonify({"ok": True, "items": db_doacoes.listar_itens_doacao(id_doacao)})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/doacoes", methods=["POST"])
def api_salvar_doacao():
    try:
        body = request.get_json(force=True)
        id_doacao = _int_or_none(body.get("id"), "ID")
        data_dt = _parse_datetime(body.get("data"))
        if not data_dt:
            raise ValueError("Informe a data e hora da doação.")
        id_frente = _int_or_none(body.get("id_frente"), "Frente")
        if id_frente is None:
            raise ValueError("Selecione uma Frente.")
        tipo = _str_or_none(body.get("tipo_doacao"))
        if tipo not in ("Dinheiro", "Produto"):
            raise ValueError("Selecione o tipo da doação (Dinheiro ou Produto).")

        valor_dinheiro = None
        itens_produto: List[Dict[str, Any]] = []
        if tipo == "Dinheiro":
            valor_dinheiro = _decimal_or_none(body.get("valor_dinheiro"), "Valor")
            if valor_dinheiro is None or valor_dinheiro <= 0:
                raise ValueError("Informe um valor maior que zero para a doação em dinheiro.")
        else:
            usados = set()
            for idx, it in enumerate(body.get("itens") or [], start=1):
                pid = _int_or_none(it.get("id_produto"), f"Produto #{idx}")
                qtd = _int_or_none(it.get("qtd"), f"Quantidade #{idx}")
                if pid is None:
                    raise ValueError(f"Item #{idx}: selecione um produto.")
                if pid in usados:
                    raise ValueError(f"Item #{idx}: produto duplicado na mesma doação.")
                if qtd is None or qtd <= 0:
                    raise ValueError(f"Item #{idx}: quantidade deve ser maior que zero.")
                usados.add(pid)
                itens_produto.append({"id_produto": pid, "qtd": qtd})

        did = db_doacoes.salvar_doacao(
            {"data": data_dt, "tipo_doacao": tipo, "id_frente": id_frente},
            valor_dinheiro=valor_dinheiro,
            itens_produto=itens_produto,
            id_doacao=id_doacao,
        )
        return jsonify({"ok": True, "id": did})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/doacoes/<int:id_doacao>", methods=["DELETE"])
def api_excluir_doacao(id_doacao: int):
    try:
        db_doacoes.excluir_doacao(id_doacao)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# REPASSES (COM VALIDAÇÃO DE SALDO)
# =====================================================================

@bp.route("/api/repasses", methods=["GET"])
def api_listar_repasses():
    try:
        return jsonify({"ok": True, "items": db_repasses.listar_repasses()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/repasses/<int:id_repasse>/itens", methods=["GET"])
def api_itens_repasse(id_repasse: int):
    try:
        return jsonify({"ok": True, "items": db_repasses.listar_itens_repasse(id_repasse)})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/repasses", methods=["POST"])
def api_salvar_repasse():
    try:
        body = request.get_json(force=True)
        id_repasse = _int_or_none(body.get("id"), "ID")
        data_dt = _parse_datetime(body.get("data"))
        if not data_dt:
            raise ValueError("Informe a data e hora do repasse.")
        cpf_crianca = _str_or_none(body.get("cpf_pessoa"))
        if not cpf_crianca:
            raise ValueError("Selecione a criança beneficiária.")

        itens: List[Dict[str, Any]] = []
        usados = set()
        for idx, it in enumerate(body.get("itens") or [], start=1):
            pid = _int_or_none(it.get("id_produto"), f"Produto #{idx}")
            qtd = _int_or_none(it.get("qtd"), f"Quantidade #{idx}")
            if pid is None:
                raise ValueError(f"Item #{idx}: selecione um produto.")
            if pid in usados:
                raise ValueError(f"Item #{idx}: produto duplicado no mesmo repasse.")
            if qtd is None or qtd <= 0:
                raise ValueError(f"Item #{idx}: quantidade deve ser maior que zero.")
            usados.add(pid)
            itens.append({"id_produto": pid, "qtd": qtd})

        rid = db_repasses.salvar_repasse(
            {"data": data_dt, "cpf_pessoa": cpf_crianca},
            itens,
            id_repasse=id_repasse,
        )
        return jsonify({"ok": True, "id": rid})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/repasses/<int:id_repasse>", methods=["DELETE"])
def api_excluir_repasse(id_repasse: int):
    try:
        db_repasses.excluir_repasse(id_repasse)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# EVENTOS (ESCALAÇÃO + PAUTA + DESPESAS DO EVENTO)
# =====================================================================

@bp.route("/api/eventos", methods=["GET"])
def api_listar_eventos():
    try:
        return jsonify({"ok": True, "items": db_eventos.listar_eventos()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/eventos/<int:id_evento>/relacoes", methods=["GET"])
def api_relacoes_evento(id_evento: int):
    try:
        return jsonify({"ok": True, "relacoes": db_eventos.carregar_relacoes_evento(id_evento)})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/eventos", methods=["POST"])
def api_salvar_evento():
    try:
        body = request.get_json(force=True)
        id_evento = _int_or_none(body.get("id"), "ID")
        nome = _str_or_none(body.get("nome"))
        if not nome:
            raise ValueError("Informe o nome do evento.")
        id_frente = _int_or_none(body.get("id_frente"), "Frente")
        if id_frente is None:
            raise ValueError("Selecione a Frente do evento.")

        dados_ev = {
            "nome": nome,
            "data_hora": _parse_datetime(body.get("data_hora")),
            "especial": bool(body.get("especial", False)),
            "programacao": _str_or_none(body.get("programacao")),
            "id_imagem": _int_or_none(body.get("id_imagem"), "Imagem"),
            "id_frente": id_frente,
            "rua": _str_or_none(body.get("rua")),
            "numero": _int_or_none(body.get("numero"), "Número"),
            "bairro": _str_or_none(body.get("bairro")),
            "cidade": _str_or_none(body.get("cidade")),
            "estado": _str_or_none(body.get("estado")),
        }

        vols: List[str] = []
        for idx, cpf in enumerate(body.get("voluntarios") or [], start=1):
            c = _str_or_none(cpf)
            if not c:
                raise ValueError(f"Voluntário #{idx}: selecione um voluntário.")
            if c in vols:
                raise ValueError(f"Voluntário #{idx}: voluntário duplicado.")
            vols.append(c)

        pauta: List[Dict[str, Any]] = []
        pauta_cpfs = set()
        for idx, item in enumerate(body.get("pauta") or [], start=1):
            c = _str_or_none(item.get("cpf_pessoa"))
            if not c:
                raise ValueError(f"Pauta #{idx}: selecione uma criança.")
            if c in pauta_cpfs:
                raise ValueError(f"Pauta #{idx}: criança duplicada na pauta.")
            pauta_cpfs.add(c)
            pauta.append({"cpf_pessoa": c, "comportamento": _str_or_none(item.get("comportamento"))})

        despesas: List[Dict[str, Any]] = []
        for idx, d in enumerate(body.get("despesas") or [], start=1):
            valor = _decimal_or_none(d.get("valor"), f"Valor da despesa #{idx}")
            if valor is None or valor <= 0:
                raise ValueError(f"Despesa #{idx}: informe um valor maior que zero.")
            id_cat = _int_or_none(d.get("id_categoriadespesa"), f"Categoria da despesa #{idx}")
            if id_cat is None:
                raise ValueError(f"Despesa #{idx}: selecione a categoria.")
            dt = _parse_datetime(d.get("data")) or dados_ev["data_hora"] or datetime.datetime.now()
            despesas.append(
                {
                    "id": _int_or_none(d.get("id"), "ID despesa"),
                    "data": dt,
                    "valor": valor,
                    "descricao": _str_or_none(d.get("descricao")),
                    "id_categoriadespesa": id_cat,
                }
            )

        eid = db_eventos.salvar_evento(dados_ev, vols, pauta, despesas, id_evento=id_evento)
        return jsonify({"ok": True, "id": eid})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/eventos/<int:id_evento>", methods=["DELETE"])
def api_excluir_evento(id_evento: int):
    try:
        db_eventos.excluir_evento(id_evento)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# DESPESAS
# =====================================================================

@bp.route("/api/despesas", methods=["GET"])
def api_listar_despesas():
    try:
        return jsonify({"ok": True, "items": db_despesas.listar_despesas()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/despesas/<int:id_despesa>/comprovante", methods=["GET"])
def api_baixar_comprovante_despesa(id_despesa: int):
    raw = db_despesas.buscar_comprovante_despesa(id_despesa)
    if not raw:
        return Response("Comprovante não encontrado.", status=404)
    mime, ext = _detectar_mime_e_ext(raw)
    return send_file(
        io.BytesIO(raw),
        mimetype=mime,
        as_attachment=True,
        download_name=f"comprovante_despesa_{id_despesa}{ext}",
    )


@bp.route("/api/despesas", methods=["POST"])
def api_salvar_despesa():
    try:
        body = request.get_json(force=True)
        id_despesa = _int_or_none(body.get("id"), "ID")
        data_dt = _parse_datetime(body.get("data"))
        if not data_dt:
            raise ValueError("Informe a data e hora da despesa.")
        valor = _decimal_or_none(body.get("valor"), "Valor")
        if valor is None or valor <= 0:
            raise ValueError("Informe um valor maior que zero.")
        id_cat = _int_or_none(body.get("id_categoriadespesa"), "Categoria")
        if id_cat is None:
            raise ValueError("Selecione uma Categoria de Despesa.")
        id_frente = _int_or_none(body.get("id_frente"), "Frente")
        if id_frente is None:
            raise ValueError("Selecione uma Frente.")

        alterar_comp = bool(body.get("alterar_comprovante", id_despesa is None))
        comp_bytes = None
        if alterar_comp and body.get("comprovante_base64"):
            comp_bytes = _decode_base64_file(body.get("comprovante_base64"))

        dados = {
            "data": data_dt,
            "valor": valor,
            "descricao": _str_or_none(body.get("descricao")),
            "id_categoriadespesa": id_cat,
            "id_evento": _int_or_none(body.get("id_evento"), "Evento"),
            "id_frente": id_frente,
            "comprovante": comp_bytes,
            "alterar_comprovante": alterar_comp,
        }
        did = db_despesas.salvar_despesa(dados, id_despesa=id_despesa)
        return jsonify({"ok": True, "id": did})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/despesas/<int:id_despesa>", methods=["DELETE"])
def api_excluir_despesa(id_despesa: int):
    try:
        db_despesas.excluir_despesa(id_despesa)
        return jsonify({"ok": True})
    except Exception as exc:
        return _erro_json(exc)


# =====================================================================
# RELATÓRIOS SQL (EXECUÇÃO LIVRE + CONSULTAS SALVAS)
# =====================================================================

@bp.route("/api/relatorios/consultas", methods=["GET"])
def api_listar_consultas():
    try:
        return jsonify({"ok": True, "items": db_relatorios.carregar_consultas_salvas()})
    except Exception as exc:
        return _erro_json(exc, 500)


@bp.route("/api/relatorios/consultas", methods=["POST"])
def api_salvar_consulta():
    try:
        body = request.get_json(force=True)
        nome = _str_or_none(body.get("nome"))
        sql = _str_or_none(body.get("sql"))
        if not nome:
            raise ValueError("Digite um nome para salvar a consulta.")
        if not sql:
            raise ValueError("Escreva o código SQL antes de salvar.")
        consultas = db_relatorios.carregar_consultas_salvas()
        atualizada = False
        for c in consultas:
            if c["nome"].lower() == nome.lower():
                c["nome"] = nome
                c["sql"] = sql
                atualizada = True
                break
        if not atualizada:
            consultas.append({"nome": nome, "sql": sql})
        db_relatorios.salvar_consultas_salvas(consultas)
        return jsonify({"ok": True, "items": consultas})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/relatorios/consultas/<int:idx>", methods=["DELETE"])
def api_excluir_consulta(idx: int):
    try:
        consultas = db_relatorios.carregar_consultas_salvas()
        if idx < 0 or idx >= len(consultas):
            raise ValueError("Consulta não encontrada.")
        consultas.pop(idx)
        db_relatorios.salvar_consultas_salvas(consultas)
        return jsonify({"ok": True, "items": consultas})
    except Exception as exc:
        return _erro_json(exc)


@bp.route("/api/relatorios/executar", methods=["POST"])
def api_executar_sql():
    try:
        body = request.get_json(force=True)
        sql_texto = body.get("sql") or ""
        colunas, linhas, duracao_ms, resumo = db_relatorios.executar_sql(sql_texto)
        linhas_fmt = []
        for row in linhas:
            linha_fmt = []
            for v in row:
                if v is None:
                    linha_fmt.append(None)
                elif isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
                    linha_fmt.append(str(v))
                elif isinstance(v, decimal.Decimal):
                    linha_fmt.append(float(v))
                elif isinstance(v, (bytes, bytearray, memoryview)):
                    linha_fmt.append(f"<{len(v)} bytes>")
                else:
                    linha_fmt.append(v)
            linhas_fmt.append(linha_fmt)
        return jsonify(
            {
                "ok": True,
                "colunas": colunas,
                "linhas": linhas_fmt,
                "duracao_ms": round(duracao_ms, 1),
                "resumo": resumo,
            }
        )
    except Exception as exc:
        return _erro_json(exc)

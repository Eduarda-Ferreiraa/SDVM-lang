# =====================================================================
# Relatório comparativo: 5 tabelas Antes / Depois / Diferença
# =====================================================================
# Junta o que já existe, sem calcular nada de novo:
#   metricas.py     -> metricas_programa, metricas_por_funcao
#   divida.py       -> resumo_td, td_por_funcao
#   acoplamento.py  -> fan_in, fan_out
#
# Três camadas:
#   dados(prog)            calcula tudo UMA vez para um programa (dicts)
#   tabelas(da, dd)        monta as 5 tabelas a partir desses dicts (puro)
#   formata / imprime      transformam as tabelas em texto
#
# As 5 tabelas (só o essencial: o detalhe por tipo de smell e as métricas
# completas por função já aparecem nas tabelas compactas da demo):
#   1. Resumo                 métricas do programa + TD
#   2. Smells por grupo       ocorrências, corrigíveis e TD de A, B e C
#   3. Prioridade             TD por função, do maior para o menor
#   4. Métricas por função    instruções, CC, fan-in e fan-out
#   5. Halstead do programa
#
#   imprime(antes)            só a coluna "antes"
#   imprime(antes, depois)    antes / depois / diferença

from dataclasses import dataclass

from .metricas import metricas_programa, metricas_por_funcao
from .divida import resumo_td, td_por_funcao
from .acoplamento import fan_in, fan_out

LARGURA_NOME = 52
LARGURA_COL = 13
AUSENTE = "—"


# ---------------------------------------------------------------------
# Fase 1: calcular tudo para um programa
# ---------------------------------------------------------------------

def _funcoes(prog) -> dict[str, dict]:
    """{nome: métricas e acoplamento} pela ordem do programa."""
    fi, fo = fan_in(prog), fan_out(prog)
    return {m["nome"]: {"instruções": m["instrucoes"],
                        "CC": m["complexidade_ciclomatica"],
                        "fan-in": fi.get(m["nome"], 0),
                        "fan-out": fo.get(m["nome"], 0)}
            for m in metricas_por_funcao(prog)}


def dados(prog) -> dict:
    """Todos os números do relatório para UM programa."""
    td = resumo_td(prog)
    return {
        "programa": metricas_programa(prog),
        "td": td,
        "grupos": td["por_grupo"],
        "td_funcoes": {f["funcao"]: f for f in td_por_funcao(prog)},   # já por TD decrescente
        "funcoes": _funcoes(prog),
    }


# ---------------------------------------------------------------------
# Fase 2: tabelas (puro: só dicts)
# ---------------------------------------------------------------------

@dataclass
class Linha:
    nome: str
    antes: object
    depois: object
    spec: str = ""              # formato do número: "d", ".2f", ...
    suf: str = ""               # sufixo do valor: " %", " €"
    suf_dif: str | None = None  # sufixo da diferença (por omissão igual a suf)


def _k(*chaves, fator=1):
    """Getter: d[c1][c2]... * fator."""
    def get(d):
        for c in chaves:
            d = d[c]
        return d * fator
    return get


def _c(rotulo, chaves, spec="", suf="", suf_dif=None, fator=1):
    return (rotulo, _k(*chaves, fator=fator), spec, suf, suf_dif)


def _linhas(campos, a, d):
    return [Linha(rotulo, get(a), get(d) if d is not None else None, spec, suf, suf_dif)
            for rotulo, get, spec, suf, suf_dif in campos]


def _sem_vazias(linhas):
    return [l for l in linhas if not (l.antes is None and l.depois is None)]


# ---- 1. Resumo ------------------------------------------------------

_RESUMO = [
    _c("LOC", ("programa", "loc"), "d"),
    _c("NOF (funções)", ("programa", "nof"), "d"),
    _c("ifs (total)", ("programa", "ifs_total"), "d"),
    _c("ciclos (total)", ("programa", "ciclos_total"), "d"),
    _c("profundidade máxima", ("programa", "profundidade_max"), "d"),
    _c("CC média", ("programa", "cc_media"), ".2f"),
    _c("CC máxima", ("programa", "cc_max"), "d"),
    _c("smells (total)", ("td", "total_smells"), "d"),
    _c("corrigíveis", ("td", "corrigiveis"), "d"),
    _c("corrigíveis (%)", ("td", "pct_corrigiveis"), ".1f", " %", " pp"),
    _c("TD (min)", ("td", "min"), ".0f"),
    _c("TD (h)", ("td", "h"), ".2f"),
    _c("TD (dias)", ("td", "dias"), ".3f"),
    _c("TD (€)", ("td", "eur"), ".2f", " €"),
    _c("rácio TD / custo de desenvolvimento", ("td", "racio"), ".2f", " %", " pp", fator=100),
    _c("classificação", ("td", "classificacao")),
]


# ---- 2. Smells por grupo --------------------------------------------

_SMELLS = [
    _c(f"grupo {g} · {rotulo}", ("grupos", g, chave), spec)
    for g in ("A", "B", "C")
    for rotulo, chave, spec in (("ocorrências", "ocorrencias", "d"),
                                ("corrigíveis", "corrigiveis", "d"),
                                ("TD (min)", "td_min", ".0f"))
]


# ---- 3. Prioridade: TD por função (maior primeiro) -------------------
# A ordem é a do TD antes; funções que só existem depois vão para o fim.

def _nomes(a, d, chave):
    return list(a[chave]) + ([n for n in d[chave] if n not in a[chave]] if d is not None else [])


def _por_funcao(a, d, chave, medidas):
    """Uma linha por (função, medida); None onde a função não existe."""
    def valor(x, nome, campo):
        return x[chave].get(nome, {}).get(campo) if x is not None else None
    return [Linha(f"{nome} · {rotulo}", valor(a, nome, campo), valor(d, nome, campo), spec)
            for nome in _nomes(a, d, chave)
            for rotulo, campo, spec in medidas]


# ---- 4. Métricas por função (com acoplamento) -----------------------

_MEDIDAS_FUNCAO = [(m, m, "d") for m in ("instruções", "CC", "fan-in", "fan-out")]


# ---- 5. Halstead do programa ----------------------------------------

_HALSTEAD = [
    ("n1 (operadores distintos)", "n1", "d"),
    ("n2 (operandos distintos)", "n2", "d"),
    ("N1 (operadores)", "N1", "d"),
    ("N2 (operandos)", "N2", "d"),
    ("vocabulário", "vocabulario", "d"),
    ("comprimento", "comprimento", "d"),
    ("volume", "volume", ".1f"),
    ("dificuldade", "dificuldade", ".2f"),
    ("esforço", "esforco", ".1f"),
]


def _tabela_halstead(a, d):
    return _linhas([_c(rotulo, ("programa", "halstead", chave), spec)
                    for rotulo, chave, spec in _HALSTEAD], a, d)


def tabelas(a: dict, d: dict | None) -> list[tuple[str, list[Linha]]]:
    """As 5 tabelas. a = dados(antes); d = dados(depois) ou None."""
    return [
        ("Resumo (métricas e dívida técnica)", _linhas(_RESUMO, a, d)),
        ("Smells por grupo", _linhas(_SMELLS, a, d)),
        ("Prioridade (TD por função, maior primeiro)",
         _por_funcao(a, d, "td_funcoes", [("TD (min)", "td_min", ".0f")])),
        ("Métricas por função (com acoplamento)",
         _sem_vazias(_por_funcao(a, d, "funcoes", _MEDIDAS_FUNCAO))),
        ("Halstead do programa", _tabela_halstead(a, d)),
    ]


# ---------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------

def _valor(v, spec, suf) -> str:
    if v is None:
        return AUSENTE
    if isinstance(v, str):
        return v
    return f"{v:{spec}}{suf}"


def _diferenca(l: Linha) -> str:
    a, d = l.antes, l.depois
    if a is None or d is None:
        return AUSENTE
    if isinstance(a, str) or isinstance(d, str):
        return "=" if a == d else f"{a} → {d}"
    texto = f"{d - a:+{l.spec}}"
    if not any(c in "123456789" for c in texto):          # +0, +0.00, -0.0 ...
        return "="
    return texto + (l.suf if l.suf_dif is None else l.suf_dif)


def formata(titulo: str, linhas: list[Linha], comparar: bool = True) -> str:
    W = LARGURA_COL
    cab = f"{'':<{LARGURA_NOME}}{'antes':>{W}}"
    if comparar:
        cab += f"{'depois':>{W}}{'diferença':>{W}}"
    out = [f"--- {titulo} ---", cab, "-" * len(cab)]
    for l in linhas:
        nome = l.nome if len(l.nome) <= LARGURA_NOME - 1 else l.nome[:LARGURA_NOME - 2] + "…"
        linha = f"{nome:<{LARGURA_NOME}}{_valor(l.antes, l.spec, l.suf):>{W}}"
        if comparar:
            linha += f"{_valor(l.depois, l.spec, l.suf):>{W}}{_diferenca(l):>{W}}"
        out.append(linha)
    return "\n".join(out)


def imprime(antes, depois=None, so_diferencas=False):
    """Imprime as 5 tabelas. Com 'depois' mostra antes / depois / diferença.
    Com so_diferencas=True esconde as linhas iguais (diferença "="): usado
    na demo, para se ver só o que o refactoring mudou."""
    a = dados(antes)
    d = dados(depois) if depois is not None else None
    for i, (titulo, linhas) in enumerate(tabelas(a, d), 1):
        if so_diferencas and d is not None:
            linhas = [l for l in linhas if _diferenca(l) != "="]
        print()
        print(formata(f"{i}. {titulo}", linhas, comparar=d is not None))
        if not linhas:
            print("(sem alterações)")
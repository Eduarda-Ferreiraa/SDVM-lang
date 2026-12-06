# =====================================================================
# Relatório comparativo: 5 tabelas Antes / Depois / Diferença
# =====================================================================
# Junta o que já existe, sem calcular nada de novo:
#   metricas.py     -> metricas_programa, metricas_por_funcao
#   divida.py       -> resumo_td, td_por_funcao, prioridade_smells
#   acoplamento.py  -> fan_in, fan_out, return_points
#
# Três camadas:
#   dados(prog)            calcula tudo UMA vez para um programa (dicts)
#   tabelas(da, dd)        monta as 5 tabelas a partir desses dicts (puro)
#   formata / imprime      transformam as tabelas em texto
#
# As 5 tabelas:
#   1. Resumo                 metricas_programa + resumo_td
#   2. Smells                 por tipo (ordem do catálogo) e por grupo A/B/C
#   3. Prioridade             por função e por tipo, do maior TD para o menor
#   4. Métricas por função    metricas_por_funcao + acoplamento
#   5. Halstead do programa
#
#   imprime(antes)            só a coluna "antes"
#   imprime(antes, depois)    antes / depois / diferença

from dataclasses import dataclass

from .metricas import metricas_programa, metricas_por_funcao
from .divida import resumo_td, td_por_funcao, prioridade_smells
from .acoplamento import fan_in, fan_out, return_points

LARGURA_NOME = 52
LARGURA_COL = 13
AUSENTE = "—"


# ---------------------------------------------------------------------
# Fase 1: calcular tudo para um programa
# ---------------------------------------------------------------------

def _funcoes(prog) -> dict[str, dict]:
    """{nome: métricas e acoplamento} pela ordem do programa."""
    fi, fo, rp = fan_in(prog), fan_out(prog), return_points(prog)
    res = {}
    for m in metricas_por_funcao(prog):
        nome = m["nome"]
        res[nome] = {
            "parâmetros": m["parametros"],
            "instruções": m["instrucoes"],
            "ifs": m["ifs"],
            "ciclos": m["ciclos"],
            "profundidade": m["profundidade"],
            "CC": m["complexidade_ciclomatica"],
            "fan-in": fi.get(nome, 0),
            "fan-out": fo.get(nome, 0),
            "returns": rp.get(nome, 0),
        }
    return res


def dados(prog) -> dict:
    """Todos os números do relatório para UM programa."""
    td = resumo_td(prog)
    return {
        "programa": metricas_programa(prog),
        "td": td,
        "grupos": td["por_grupo"],
        "smells": {i["codigo"]: i for i in prioridade_smells(prog)},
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
    _c("LLOC (instruções lógicas)", ("programa", "lloc"), "d"),
    _c("densidade de código", ("programa", "densidade_codigo"), ".2f"),
    _c("NOF (funções)", ("programa", "nof"), "d"),
    _c("instruções (total)", ("programa", "instrucoes_total"), "d"),
    _c("ifs (total)", ("programa", "ifs_total"), "d"),
    _c("ciclos (total)", ("programa", "ciclos_total"), "d"),
    _c("profundidade máxima", ("programa", "profundidade_max"), "d"),
    _c("CC média", ("programa", "cc_media"), ".2f"),
    _c("CC máxima", ("programa", "cc_max"), "d"),
    _c("smells (total)", ("td", "total_smells"), "d"),
    _c("corrigíveis", ("td", "corrigiveis"), "d"),
    _c("corrigíveis (%)", ("td", "pct_corrigiveis"), ".1f", " %", " pp"),
    _c("smells por 100 LOC", ("td", "densidade_smells"), ".2f"),
    _c("TD (min)", ("td", "min"), ".0f"),
    _c("TD (h)", ("td", "h"), ".2f"),
    _c("TD (dias)", ("td", "dias"), ".3f"),
    _c("TD (€)", ("td", "eur"), ".2f", " €"),
    _c("rácio TD / custo de desenvolvimento", ("td", "racio"), ".2f", " %", " pp", fator=100),
    _c("classificação", ("td", "classificacao")),
]


# ---- 2. Smells (por tipo e por grupo) -------------------------------

def _ordem_catalogo(codigo):
    return (codigo[0], int(codigo[1:]))


_MEDIDAS_SMELL = [("ocorrências", "ocorrencias", "d"),
                  ("corrigíveis", "corrigiveis", "d"),
                  ("TD (min)", "td_min", ".0f")]


def _tabela_smells(a, d):
    sa = a["smells"]
    sd = d["smells"] if d is not None else {}
    linhas = []
    for c in sorted(set(sa) | set(sd), key=_ordem_catalogo):
        nome = (sa.get(c) or sd.get(c))["nome"]
        for rotulo, chave, spec in _MEDIDAS_SMELL:
            # um tipo que não aparece de um lado tem 0 aí (foi corrigido ou não existe)
            linhas.append(Linha(f"{c} {nome} · {rotulo}",
                                sa.get(c, {}).get(chave, 0),
                                sd.get(c, {}).get(chave, 0) if d is not None else None,
                                spec))
    campos = []
    for g in ("A", "B", "C"):
        campos += [
            _c(f"grupo {g} · ocorrências", ("grupos", g, "ocorrencias"), "d"),
            _c(f"grupo {g} · corrigíveis", ("grupos", g, "corrigiveis"), "d"),
            _c(f"grupo {g} · TD (min)", ("grupos", g, "td_min"), ".0f"),
        ]
    return linhas + _linhas(campos, a, d)


# ---- 3. Prioridade (por função e por tipo, maior TD primeiro) -------

def _tabela_prioridade(a, d):
    linhas = []

    fa = a["td_funcoes"]
    fd = d["td_funcoes"] if d is not None else {}
    nomes = list(fa) + [n for n in fd if n not in fa]           # ordem do TD antes
    for n in nomes:
        for rotulo, chave, spec in (("TD (min)", "td_min", ".0f"), ("ocorrências", "ocorrencias", "d")):
            linhas.append(Linha(f"função {n} · {rotulo}",
                                fa[n][chave] if n in fa else None,
                                (fd[n][chave] if n in fd else None) if d is not None else None,
                                spec))

    sa = a["smells"]
    sd = d["smells"] if d is not None else {}
    codigos = sorted(set(sa) | set(sd),
                     key=lambda c: (-sa.get(c, {}).get("td_min", 0),
                                    -sd.get(c, {}).get("td_min", 0), c))
    for c in codigos:
        nome = (sa.get(c) or sd.get(c))["nome"]
        linhas.append(Linha(f"tipo {c} {nome} · TD (min)",
                            sa.get(c, {}).get("td_min", 0),
                            sd.get(c, {}).get("td_min", 0) if d is not None else None,
                            ".0f"))
    return linhas


# ---- 4. Métricas por função (com acoplamento) -----------------------

_MEDIDAS_FUNCAO = ["parâmetros", "instruções", "ifs", "ciclos", "profundidade",
                   "CC", "fan-in", "fan-out", "returns"]


def _tabela_funcoes(a, d):
    nomes = list(a["funcoes"])
    if d is not None:
        nomes += [n for n in d["funcoes"] if n not in a["funcoes"]]
    linhas = []
    for nome in nomes:
        for medida in _MEDIDAS_FUNCAO:
            va = a["funcoes"].get(nome, {}).get(medida)
            vd = d["funcoes"].get(nome, {}).get(medida) if d is not None else None
            linhas.append(Linha(f"{nome} · {medida}", va, vd, "d"))
    return _sem_vazias(linhas)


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
    ("tempo (s)", "tempo_seg", ".1f"),
    ("bugs estimados", "bugs_estimados", ".3f"),
    ("nível do programa", "nivel_programa", ".3f"),
]


def _tabela_halstead(a, d):
    return _linhas([_c(rotulo, ("programa", "halstead", chave), spec)
                    for rotulo, chave, spec in _HALSTEAD], a, d)


def tabelas(a: dict, d: dict | None) -> list[tuple[str, list[Linha]]]:
    """As 5 tabelas. a = dados(antes); d = dados(depois) ou None."""
    return [
        ("Resumo (métricas e dívida técnica)", _linhas(_RESUMO, a, d)),
        ("Smells por tipo e por grupo", _tabela_smells(a, d)),
        ("Prioridade (maior TD primeiro)", _tabela_prioridade(a, d)),
        ("Métricas por função (com acoplamento)", _tabela_funcoes(a, d)),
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


def imprime(antes, depois=None):
    """Imprime as 5 tabelas. Com 'depois' mostra antes / depois / diferença."""
    a = dados(antes)
    d = dados(depois) if depois is not None else None
    for i, (titulo, linhas) in enumerate(tabelas(a, d), 1):
        print()
        print(formata(f"{i}. {titulo}", linhas, comparar=d is not None))

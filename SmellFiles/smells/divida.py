# =====================================================================
# Dívida Técnica (TD) — Modelo SQALE (SonarQube)
# =====================================================================

from collections import defaultdict

from StrategicProg.pyztrategic.zipper import toZipper
from StrategicProg.pyztrategic import strategy as st

from projeto1.SDVM_lang.ParserFiles.parser.declarations import FunctionDefinition

from .analise import falha, contexto
from .catalogo import seleciona
from .detecao import detetar, relatorio, divida_tecnica, corrigivel
from .metricas import loc

from .analise_c import recolhe_z

SALARIO_MES = 1500.0
HORAS_MES = 176.0          # 22 dias x 8 h
HORAS_DIA = 8.0
MIN_POR_LOC = 28.8         # 0,06 dias x 8 h x 60 min (padrão SonarQube)
EUROS_POR_MIN = SALARIO_MES / HORAS_MES / 60.0

GRELHA_RATING = [
    (0.05, "A"),
    (0.10, "B"),
    (0.20, "C"),
    (0.50, "D"),
]


def classificar_racio(racio: float) -> str:
    """Maintainability rating do SonarQube (A até 5%, B 6-10%, C 11-20%, D 21-50%, E >50%)."""
    for limite, classe in GRELHA_RATING:
        if racio <= limite:
            return classe
    return "E"


def td_por_grupo(prog) -> dict[str, dict]:
    """Subtotais de ocorrências, corrigíveis e TD (min) por grupo (A, B, C)."""
    grupos = {g: {"ocorrencias": 0, "corrigiveis": 0, "td_min": 0} for g in ("A", "B", "C")}
    for codigo, _nome, n, ok, _custo, td in relatorio(prog):
        g = codigo[0]
        if g in grupos:
            grupos[g]["ocorrencias"] += n
            grupos[g]["corrigiveis"] += ok
            grupos[g]["td_min"] += td
    return grupos


def resumo_td(prog) -> dict:
    """Resumo completo da Dívida Técnica do programa (modelo SQALE)."""
    linhas = relatorio(prog)
    td_min = sum(td for *_, td in linhas)
    total_smells = sum(n for _, _, n, *_ in linhas)
    total_corr = sum(ok for _, _, _, ok, *_ in linhas)
    n_loc = loc(prog)

    custo_desenvolvimento = n_loc * MIN_POR_LOC
    racio = (td_min / custo_desenvolvimento) if custo_desenvolvimento > 0 else 0.0

    return {
        "min": td_min,
        "h": td_min / 60.0,
        "dias": td_min / (60.0 * HORAS_DIA),
        "eur": td_min * EUROS_POR_MIN,
        "racio": racio,
        "classificacao": classificar_racio(racio),
        "total_smells": total_smells,
        "corrigiveis": total_corr,
        "pct_corrigiveis": (total_corr / total_smells * 100.0) if total_smells > 0 else 100.0,
        "densidade_smells": (total_smells / n_loc * 100.0) if n_loc > 0 else 0.0,
        "por_grupo": td_por_grupo(prog),
    }


def _funcao_envolvente(n, z) -> str:
    """Devolve o nome da FunctionDefinition (o próprio nó ou um antecessor)."""
    if isinstance(n, FunctionDefinition):
        return n.name
    if z.path and z.path.pnodes:
        for anc in reversed(z.path.pnodes):
            if isinstance(anc, FunctionDefinition):
                return anc.name
    return "<global>"


def td_por_funcao(prog) -> list[dict]:
    """Smells e TD (min) por função (usando contexto global + zipper),
    ordenados do maior TD para o menor (priorização)."""
    ctx = contexto(prog)
    catalogo = seleciona()
    acumulado = defaultdict(lambda: {"ocorrencias": 0, "corrigiveis": 0, "td_min": 0})

    for decl in prog.declarations:
        if isinstance(decl, FunctionDefinition):
            _ = acumulado[decl.name]

    def worker_z(n, z):
        achados = [
            (_funcao_envolvente(n, z), corrigivel(s, n, ctx), s.custo_min)
            for s in catalogo
            if s.deteta(n, ctx)
        ]
        if not achados:
            falha()
        return achados

    for fn_nome, ok, custo in recolhe_z(worker_z, prog):
        acumulado[fn_nome]["ocorrencias"] += 1
        if ok:
            acumulado[fn_nome]["corrigiveis"] += 1
        acumulado[fn_nome]["td_min"] += custo

    resultado = [{"funcao": nome, **dados} for nome, dados in acumulado.items()]
    resultado.sort(key=lambda item: (-item["td_min"], -item["ocorrencias"], item["funcao"]))
    return resultado


def prioridade_smells(prog) -> list[dict]:
    """Tipos de smell detetados ordenados pelo maior impacto de TD (min)."""
    itens = [
        {
            "codigo": c,
            "nome": nome,
            "ocorrencias": n,
            "corrigiveis": ok,
            "custo_min": custo,
            "td_min": td,
        }
        for c, nome, n, ok, custo, td in relatorio(prog)
        if n > 0
    ]
    itens.sort(key=lambda item: (-item["td_min"], -item["ocorrencias"], item["codigo"]))
    return itens
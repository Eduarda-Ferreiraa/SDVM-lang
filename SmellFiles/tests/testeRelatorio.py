"""Testes do relatorio.py (5 tabelas Antes / Depois / Diferença).

    cd ~/DVMS
    python3 -m projeto1.SDVM_lang.SmellFiles.tests.testeRelatorio

Duas partes:
  - unitários: dicts escritos à mão (os mesmos formatos de metricas, divida e
    acoplamento), com os valores esperados contados à mão;
  - integração: um programa real da demo, corrigido, a passar por imprime().
"""
import contextlib
import io
import re
import sys

from projeto1.SDVM_lang.SmellFiles.smells import relatorio as R


def verifica(descricao, obtido, esperado, erros):
    if obtido != esperado:
        erros.append(f"{descricao}: esperado {esperado!r}, obtido {obtido!r}")


def linha_de(texto, prefixo):
    """Primeira linha do texto que começa por prefixo."""
    return next((l for l in texto.splitlines() if l.startswith(prefixo)), None)


def campos(linha):
    """Rótulo e valores de uma linha formatada (separados por 2+ espaços)."""
    return [p for p in re.split(r"\s{2,}", linha.strip()) if p] if linha else None


# ---------------------------------------------------------------- dados à mão

def halstead(volume):
    return {"n1": 4, "n2": 3, "N1": 8, "N2": 6, "vocabulario": 7, "comprimento": 14,
            "volume": volume, "dificuldade": 4.0, "esforco": volume * 4, "tempo_seg": volume * 4 / 18,
            "bugs_estimados": volume / 3000, "nivel_programa": 0.25}


def smell(codigo, nome, n, ok, custo):
    return {"codigo": codigo, "nome": nome, "ocorrencias": n, "corrigiveis": ok,
            "custo_min": custo, "td_min": n * custo}


def fn(instrucoes, cc, ifs=0):
    return {"parâmetros": 1, "instruções": instrucoes, "ifs": ifs, "ciclos": 0,
            "profundidade": 1, "CC": cc, "fan-in": 0, "fan-out": 0, "returns": 1}


def dados_exemplo(td_min, smells, funcoes, td_funcoes, classe, racio, vol, loc=20):
    return {
        "programa": {
            "loc": loc, "lloc": 15, "densidade_codigo": 0.75, "nof": len(funcoes),
            "instrucoes_total": 12, "ifs_total": 3, "ciclos_total": 1,
            "profundidade_max": 2, "cc_media": 2.5, "cc_max": 4, "halstead": halstead(vol),
        },
        "td": {
            "min": td_min, "h": td_min / 60, "dias": td_min / 480, "eur": td_min * 0.142,
            "racio": racio, "classificacao": classe,
            "total_smells": sum(s["ocorrencias"] for s in smells), "corrigiveis": 2,
            "pct_corrigiveis": 50.0, "densidade_smells": 20.0,
        },
        "grupos": {
            "A": {"ocorrencias": 1, "corrigiveis": 1, "td_min": 3},
            "B": {"ocorrencias": 0, "corrigiveis": 0, "td_min": 0},
            "C": {"ocorrencias": sum(s["ocorrencias"] for s in smells if s["codigo"][0] == "C"),
                  "corrigiveis": 0,
                  "td_min": sum(s["td_min"] for s in smells if s["codigo"][0] == "C")},
        },
        "smells": {s["codigo"]: s for s in smells},
        "td_funcoes": {f["funcao"]: f for f in td_funcoes},
        "funcoes": funcoes,
    }


def td_f(nome, n, td):
    return {"funcao": nome, "ocorrencias": n, "corrigiveis": 0, "td_min": td}


ANTES = dados_exemplo(
    60,
    [smell("A1", "operação neutra", 1, 1, 3), smell("C9", "código duplicado", 1, 0, 30),
     smell("C6", "identificador curto", 2, 0, 2)],
    {"f": fn(6, 4, 3), "g": fn(6, 1)},
    [td_f("f", 3, 50), td_f("<global>", 1, 10)],
    "B", 0.08, 100.0)

DEPOIS = dados_exemplo(
    30,
    [smell("A1", "operação neutra", 0, 0, 3), smell("C6", "identificador curto", 2, 0, 2)],
    {"f": fn(4, 2, 1), "g": fn(6, 1), "h": fn(1, 1)},
    [td_f("f", 2, 20), td_f("h", 0, 0)],
    "A", 0.04, 80.0)


def texto_tabela(i, a=ANTES, d=DEPOIS):
    titulo, linhas = R.tabelas(a, d)[i]
    return R.formata(f"{i + 1}. {titulo}", linhas, comparar=d is not None)


def t_cinco_tabelas():
    erros = []
    tabs = R.tabelas(ANTES, DEPOIS)
    verifica("nº de tabelas", len(tabs), 5, erros)
    verifica("títulos", [t.split(" (")[0] for t, _ in tabs],
             ["Resumo", "Smells por tipo e por grupo", "Prioridade", "Métricas por função", "Halstead do programa"],
             erros)
    return erros


def t_resumo():
    erros = []
    t = texto_tabela(0)
    verifica("LOC sem alteração", campos(linha_de(t, "LOC")), ["LOC", "20", "20", "="], erros)
    verifica("TD (min) desce 30", campos(linha_de(t, "TD (min)")), ["TD (min)", "60", "30", "-30"], erros)
    verifica("TD (€)", campos(linha_de(t, "TD (€)")), ["TD (€)", "8.52 €", "4.26 €", "-4.26 €"], erros)
    verifica("rácio em pontos percentuais", campos(linha_de(t, "rácio")),
             ["rácio TD / custo de desenvolvimento", "8.00 %", "4.00 %", "-4.00 pp"], erros)
    verifica("classificação muda (texto)", campos(linha_de(t, "classificação")),
             ["classificação", "B", "A", "B → A"], erros)
    verifica("smells (total) 4 -> 2", campos(linha_de(t, "smells (total)")), ["smells (total)", "4", "2", "-2"], erros)
    return erros


def t_smells():
    erros = []
    t = texto_tabela(1)
    verifica("A1 desaparece", campos(linha_de(t, "A1 operação neutra · ocorr")),
             ["A1 operação neutra · ocorrências", "1", "0", "-1"], erros)
    verifica("C9 corrigido pelo refactoring", campos(linha_de(t, "C9 código duplicado · TD")),
             ["C9 código duplicado · TD (min)", "30", "0", "-30"], erros)
    verifica("C6 igual", campos(linha_de(t, "C6 identificador curto · TD")),
             ["C6 identificador curto · TD (min)", "4", "4", "="], erros)
    codigos = [l.split()[0] for l in t.splitlines() if " · ocorrências" in l and l[0] in "ABC" and l[1].isdigit()]
    verifica("ordem do catálogo", codigos, ["A1", "C6", "C9"], erros)
    verifica("grupo C TD", campos(linha_de(t, "grupo C · TD")), ["grupo C · TD (min)", "34", "4", "-30"], erros)
    verifica("grupo B tudo a 0", campos(linha_de(t, "grupo B · TD")), ["grupo B · TD (min)", "0", "0", "="], erros)
    # um tipo que só aparece depois (injeção) conta 0 antes
    a2 = dados_exemplo(0, [], {"f": fn(1, 1)}, [], "A", 0.0, 0.0)
    d2 = dados_exemplo(60, [smell("C9", "código duplicado", 2, 0, 30)], {"f": fn(1, 1)}, [], "B", 0.1, 0.0)
    t2 = texto_tabela(1, a2, d2)
    verifica("C9 só depois", campos(linha_de(t2, "C9 código duplicado · TD")),
             ["C9 código duplicado · TD (min)", "0", "60", "+60"], erros)
    return erros


def t_prioridade():
    erros = []
    t = texto_tabela(2)
    verifica("função f TD", campos(linha_de(t, "função f · TD")), ["função f · TD (min)", "50", "20", "-30"], erros)
    verifica("<global> deixa de existir", campos(linha_de(t, "função <global> · TD")),
             ["função <global> · TD (min)", "10", "—", "—"], erros)
    verifica("função só depois", campos(linha_de(t, "função h · TD")),
             ["função h · TD (min)", "—", "0", "—"], erros)
    tipos = [l.split()[1] for l in t.splitlines() if l.startswith("tipo ")]
    # TD antes: C9 = 30, C6 = 2 x 2 = 4, A1 = 3
    verifica("tipos por TD antes decrescente", tipos, ["C9", "C6", "A1"], erros)
    return erros


def t_funcoes():
    erros = []
    t = texto_tabela(3)
    verifica("f: CC 4 -> 2", campos(linha_de(t, "f · CC")), ["f · CC", "4", "2", "-2"], erros)
    verifica("f: ifs 3 -> 1", campos(linha_de(t, "f · ifs")), ["f · ifs", "3", "1", "-2"], erros)
    verifica("g sem alteração", campos(linha_de(t, "g · CC")), ["g · CC", "1", "1", "="], erros)
    verifica("função nova só existe depois", campos(linha_de(t, "h · CC")), ["h · CC", "—", "1", "—"], erros)
    verifica("<global> não tem métricas", linha_de(t, "<global>"), None, erros)
    verifica("fan-in presente", linha_de(t, "f · fan-in") is not None, True, erros)
    return erros


def t_halstead():
    erros = []
    t = texto_tabela(4)
    verifica("12 linhas", len(t.splitlines()) - 3, 12, erros)
    verifica("volume 100 -> 80", campos(linha_de(t, "volume")), ["volume", "100.0", "80.0", "-20.0"], erros)
    verifica("n1 igual", campos(linha_de(t, "n1")), ["n1 (operadores distintos)", "4", "4", "="], erros)
    return erros


def t_so_antes():
    erros = []
    for i in range(5):
        titulo, linhas = R.tabelas(ANTES, None)[i]
        t = R.formata(titulo, linhas, comparar=False)
        verifica(f"tabela {i + 1} sem coluna depois", "depois" in t, False, erros)
    t = R.formata(*R.tabelas(ANTES, None)[0], comparar=False)
    verifica("TD só antes", campos(linha_de(t, "TD (min)")), ["TD (min)", "60"], erros)
    return erros


def t_nomes_longos():
    erros = []
    t = R.formata("t", [R.Linha("x" * 80, 1, 1, "d")])
    verifica("nome longo cortado", max(len(x) for x in t.splitlines()) <= R.LARGURA_NOME + 3 * R.LARGURA_COL, True, erros)
    return erros


# ---------------------------------------------------------------- integração

def t_integracao():
    """Programa real da demo: corrigir e imprimir as 5 tabelas."""
    from projeto1.SDVM_lang.ParserFiles.parser.parser import program
    from projeto1.SDVM_lang.SmellFiles.smells.refactoring import corrigir
    from projeto1.SDVM_lang.SmellFiles.smells.divida import resumo_td
    from projeto1.SDVM_lang.SmellFiles.demo.exemplos_demo import DEMOS

    erros = []
    prog = program.parse(DEMOS[0][1])
    corrigido, _ = corrigir(prog)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        R.imprime(prog, corrigido)
    saida = buf.getvalue()

    for i in range(1, 6):
        verifica(f"tabela {i} impressa", f"--- {i}. " in saida, True, erros)

    ta, td = resumo_td(prog), resumo_td(corrigido)
    obtido = campos(linha_de(saida, "TD (min)"))[1:3]
    verifica("TD (min) antes e depois = resumo_td", obtido, [f"{ta['min']:.0f}", f"{td['min']:.0f}"], erros)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        R.imprime(prog)
    verifica("imprime só com 'antes'", "diferença" in buf.getvalue(), False, erros)
    return erros


TESTES = [t_cinco_tabelas, t_resumo, t_smells, t_prioridade, t_funcoes, t_halstead,
          t_so_antes, t_nomes_longos, t_integracao]


def main():
    falhas = 0
    for t in TESTES:
        try:
            erros = t()
        except Exception as e:
            erros = [f"{type(e).__name__}: {str(e)[:200]}"]
        falhas += bool(erros)
        print(f"{'OK  ' if not erros else 'FAIL'} {t.__name__}")
        for e in erros:
            print(f"       {e}")
    print("\n" + ("TUDO OK" if falhas == 0 else f"{falhas} TESTE(S) COM FALHAS"))
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()

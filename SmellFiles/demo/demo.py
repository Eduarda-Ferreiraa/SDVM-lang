"""Demonstração para a apresentação.

Para cada programa de exemplos_demo.py mostra:
  1. o código;
  2. os smells (relatório) e o TD;
  3. o refactoring: o que foi aplicado, as linhas que mudaram e os smells
     que sobram;
  4. o relatório antes / depois (relatorio.py), só com o que mudou;
  5. uma injeção aleatória de smells (as linhas que mudaram) e a correção a
     desfazê-la.

Para ser curta, a demo mostra as DIFERENÇAS e não o programa inteiro outra
vez (as linhas com "-" saem, as com "+" entram, com o nº da linha), e o
relatório esconde as linhas iguais. As métricas completas veem-se com
relatorio.imprime(prog) ou nos testes.

    cd ~/DVMS
    python3 -m projeto1.SDVM_lang.SmellFiles.demo.demo                    # todos
    python3 -m projeto1.SDVM_lang.SmellFiles.demo.demo stock              # só um
    python3 -m projeto1.SDVM_lang.SmellFiles.demo.demo stock --seed 3     # outros sítios
    python3 -m projeto1.SDVM_lang.SmellFiles.demo.demo --aleatorio        # tipos sorteados
    python3 -m projeto1.SDVM_lang.SmellFiles.demo.demo --com-b            # injeta também B

Injeção: por omissão injeta UM smell de cada tipo (A1..A7), em sítios
escolhidos ao acaso (injetar_varios), para se verem todas as categorias.
Com --aleatorio usa o injetar_aleatorio (sorteia os tipos e quantos de cada).
A seed por omissão é diferente em cada programa; --seed N fixa-a.

Quando o relatorio.py (Membro 1) estiver pronto, a parte do TD passa a usar o
relatorio.imprime / divida.resumo_td: ver as marcas PROVISÓRIO.
"""
import difflib
import sys

from projeto1.SDVM_lang.ParserFiles.parser.parser import program
from projeto1.SDVM_lang.SmellFiles.smells.prettyPrinter import pretty
from projeto1.SDVM_lang.SmellFiles.smells.detecao import imprime_relatorio
from projeto1.SDVM_lang.SmellFiles.smells.divida import resumo_td
from projeto1.SDVM_lang.SmellFiles.smells import relatorio
from projeto1.SDVM_lang.SmellFiles.smells.refactoring import corrigir
from projeto1.SDVM_lang.SmellFiles.smells.injecao import injetar_aleatorio, injetar_varios
from projeto1.SDVM_lang.SmellFiles.demo.exemplos_demo import DEMOS

A = ["A1", "A2", "A3", "A4", "A5", "A6", "A7"]
B = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"]

# ---------------------------------------------------------------------

def titulo(texto):
    print("\n" + "=" * 78 + f"\n{texto}\n" + "=" * 78)


def secao(texto):
    print(f"\n--- {texto} " + "-" * (73 - len(texto)))


def mostra_codigo(prog):
    for i, linha in enumerate(pretty(prog).splitlines(), 1):
        print(f"{i:3}  {linha}")


def mostra_diferencas(antes, depois):
    """Só as linhas que mudaram (como um diff): "-" sai, "+" entra.
    O nº é o da linha no programa de antes ("-") ou no de depois ("+")."""
    a, d = pretty(antes).splitlines(), pretty(depois).splitlines()
    blocos = [b for b in difflib.SequenceMatcher(None, a, d).get_opcodes() if b[0] != "equal"]
    for k, (_, i1, i2, j1, j2) in enumerate(blocos):
        if k:
            print("     ...")
        for i in range(i1, i2):
            print(f"-{i + 1:3}  {a[i]}")
        for j in range(j1, j2):
            print(f"+{j + 1:3}  {d[j]}")


def demo(nome, src, seed, aleatorio=False, tipos=A):
    prog = program.parse(src)

    titulo(f"PROGRAMA: {nome}")
    secao("código")
    mostra_codigo(prog)

    secao("smells antes do refactoring")
    imprime_relatorio(prog, so_encontrados=True)
    t = resumo_td(prog)
    print(f"\nTD: {t['min']} min = {t['h']:.2f} h = {t['eur']:.2f} €   "
          f"rácio {t['racio'] * 100:.2f} %   classificação {t['classificacao']}")

    corrigido, aplicados = corrigir(prog)
    secao("refactoring")
    print("aplicados:", ", ".join(f"{c} x{n}" for c, n in sorted(aplicados.items())))
    print()
    mostra_diferencas(prog, corrigido)

    secao("smells depois do refactoring (sobram os não corrigíveis e os só de reporte)")
    imprime_relatorio(corrigido, so_encontrados=True)

    secao("antes / depois (só o que mudou)")
    relatorio.imprime(prog, corrigido, so_diferencas=True)

    if aleatorio:
        secao(f"injeção aleatória no programa corrigido (seed {seed}, tipos sorteados, até 2 de cada)")
        injetado, feitos = injetar_aleatorio(corrigido, seed=seed, limite=2, tipos=tipos)
    else:
        secao(f"injeção no programa corrigido: um de cada tipo, sítios ao acaso (seed {seed})")
        injetado, feitos = injetar_varios(corrigido, {c: 1 for c in tipos}, seed=seed)
    print("injetados:", ", ".join(f"{c} x{n}" for c, n in sorted(feitos.items()) if n))
    sem_sitio = [c for c, n in sorted(feitos.items()) if n == 0]
    if sem_sitio:
        print("sem sítio onde injetar:", ", ".join(sem_sitio))
    print()
    mostra_diferencas(corrigido, injetado)
    print()
    imprime_relatorio(injetado, tipos, so_encontrados=True)
    volta = corrigir(injetado)[0] == corrigido
    print(f"\ncorrigir o injetado devolve o programa corrigido: {'sim' if volta else 'NÃO'}")


def main():
    args = sys.argv[1:]
    seed = None
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    aleatorio = "--aleatorio" in args
    tipos = A + B if "--com-b" in args else A
    escolhidos = [a for a in args if not a.startswith("--")]
    for k, (nome, src, *_) in enumerate(DEMOS):
        if not escolhidos or nome in escolhidos:
            demo(nome, src, seed if seed is not None else 7 + k, aleatorio, tipos)


if __name__ == "__main__":
    main()
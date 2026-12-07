# =====================================================================
# Análise do programa: perguntas que os smells fazem sobre uma expressão
# =====================================================================
#   puro(e)            e não tem chamadas de função nem divisões que possam falhar?
#   tipos_de(e, ctx)   que tipo(s) pode ter e?  {"int"}, {"bool"}, ...
#   eh_booleana / eh_numerica / eh_double / promovida
#
# Os smells usam-nas nas condições: x * 0 -> 0 só se x for puro;
# x == true -> x só se x for bool; c + 0 -> c não se c for char; ...
# Ficam aqui (e não em cada ficheiro de smells) porque os outros grupos
# também precisam delas: B2 "ramos iguais" precisa de puro, C7 "variável
# não usada" precisa das declarações.
#
# Secções:
#   1. estratégias auxiliares   falha, se_aplica, recolhe, recolhe_z, pai
#   2. pureza e tipos           (smells A e B)
#   3. recolhas para os C       (fase 1 da "análise em duas fases")
#   4. contexto                 o que se calcula uma vez por programa
#
# Este ficheiro não importa nenhum outro do projeto: todos os outros
# (smells, metricas, injecao, detecao, ...) importam daqui, sem ciclos.

import random
from collections import Counter
from dataclasses import dataclass, field

from StrategicProg.pyztrategic.zipper import toZipper
from StrategicProg.pyztrategic import strategy as st

from projeto1.SDVM_lang.ParserFiles.parser.expressionParser import (
    IntLit, FloatLit, BoolLit, CharLit, StringLit, Ident, Or, And, Equals, NotEquals,
    LessThan, LessEqual, GreaterThan, GreaterEqual, Add, Sub, Mul, Div, Mod, UnaryOp,
    Cast, Index, FuncCall,
)
from projeto1.SDVM_lang.ParserFiles.parser.declarations import (
    VariableDeclaration, ArrayDeclaration, Parameter, FunctionDefinition,
)
from projeto1.SDVM_lang.ParserFiles.parser.statements import Assignment, ArrayAssignment, Read
from projeto1.SDVM_lang.ParserFiles.parser.control_flow import Block, ForStatement

LITERAIS = (IntLit, FloatLit, BoolLit, CharLit, StringLit)
MIN_INSTRUCOES = 3      # C9: um bloco só conta para duplicação se tiver pelo menos tantas instruções


# ---------------------------------------------------------------------
# 1. Estratégias auxiliares (usadas em todo o projeto)
# ---------------------------------------------------------------------

def falha():
    """'este nó não é do tipo que esta regra trata' (não é um erro)."""
    raise st.StrategicError


def se_aplica(corrige, n, ctx) -> bool:
    """A função corrige_X aplica-se ao nó n? Usada pelos smells em que
    "é smell" e "pode ser corrigido" são a mesma coisa (ex.: A1)."""
    try:
        corrige(n, ctx)
        return True
    except st.StrategicError:
        return False


def recolhe(worker, no) -> list:
    """failTU `adhocTU` worker, aplicada a todos os nós (full_tdTU):
    junta as listas que o worker devolve nos nós em que não falha."""
    return st.full_tdTU(lambda z: st.adhocTU(st.failTU, worker, z), toZipper(no))


def recolhe_z(worker, no) -> list:
    """Igual, mas o worker recebe também o zipper (adhocTUZ), para ver onde
    o nó está: o pai, os antecessores, a posição entre os irmãos."""
    return st.full_tdTU(lambda z: st.adhocTUZ(st.failTU, worker, z), toZipper(no))


def pai(z):
    """O nó pai do nó onde o zipper está (None na raiz)."""
    return z.path.pnodes[-1] if z.path and z.path.pnodes else None


# ---------------------------------------------------------------------
# 2. Pureza: avaliar e não tem efeitos nem pode falhar.
# Na SDVM-lang o único efeito lateral numa expressão é uma FuncCall; o que
# pode falhar é dividir por zero. Uma divisão só é segura se o divisor for
# um literal diferente de 0 (senão (1 / 0) * 0 -> 0 escondia o erro).
# ---------------------------------------------------------------------

def impuro(n):
    match n:
        case FuncCall():
            return [n]
        case Div(_, d) | Mod(_, d) if not (isinstance(d, (IntLit, FloatLit)) and d.v != 0):
            return [n]
        case _:
            falha()


def puro(e) -> bool:
    """Recolhe os nós impuros (full_tdTU) e vê se não há nenhum.
    Não se usa once_tdTP (pararia no primeiro): nesta biblioteca, ao chegar a
    uma folha o oneTPdown volta a lançar o AttributeError de None.down(), que
    o choiceTP não apanha, e a procura é interrompida antes de ver os irmãos
    seguintes (a própria biblioteca marca como "broken" o que usa once_*)."""
    return recolhe(impuro, e) == []


# ---------------------------------------------------------------------
# 2. Tipos: tipo declarado de cada nome (variáveis, arrays, parâmetros, funções)
# Ignora o âmbito: um nome declarado com tipos diferentes fica com vários,
# e os refactorings que dependem dele não se aplicam (conservador).
# ---------------------------------------------------------------------

def declaracao(n):
    match n:
        case VariableDeclaration(t, nome, _) | Parameter(t, nome) | FunctionDefinition(t, nome, _, _):
            return [(nome, t)]
        case ArrayDeclaration(t, nome, _, _):
            return [(nome, t + "[]")]               # int a[3] -> "int[]"
        case _:
            falha()


def tipos_declarados(prog) -> dict[str, set[str]]:
    tipos = {}
    for nome, t in recolhe(declaracao, prog):
        tipos.setdefault(nome, set()).add(t)
    return tipos


def tipos_de(e, ctx) -> set[str]:
    """Tipos possíveis de e. Conjunto vazio = desconhecido (ou não é expressão).
    Recursiva porque o tipo de uma expressão depende do dos filhos (como
    uma gramática de atributos sintetizados), não é uma recolha."""
    match e:
        case IntLit():    return {"int"}
        case FloatLit():  return {"double"}
        case BoolLit():   return {"bool"}
        case CharLit():   return {"char"}
        case StringLit(): return {"string"}
        case Index(nome, _):                        # a[i]: tipo do elemento
            return {t.removesuffix("[]") for t in ctx.tipos.get(nome, set())}
        case Ident(nome) | FuncCall(nome, _):
            return set(ctx.tipos.get(nome, set()))
        case Cast(t, _):
            return {t}
        case Or() | And() | UnaryOp("!", _) | Equals() | NotEquals() | LessThan() \
                | LessEqual() | GreaterThan() | GreaterEqual():
            return {"bool"}
        case UnaryOp(_, x):                         # + e - : char/bool -> int
            return {"double" if t == "double" else "int" for t in tipos_de(x, ctx)}
        case Add(l, r) | Sub(l, r) | Mul(l, r) | Div(l, r) | Mod(l, r):
            tl, tr = tipos_de(l, ctx), tipos_de(r, ctx)
            if not tl or not tr:
                return set()
            if tl == {"double"} or tr == {"double"}:
                return {"double"}
            return {"int", "double"} if "double" in tl | tr else {"int"}
        case _:
            return set()


def eh_booleana(e, ctx) -> bool:
    return tipos_de(e, ctx) == {"bool"}


def eh_double(e, ctx) -> bool:
    return tipos_de(e, ctx) == {"double"}


def eh_numerica(e, ctx) -> bool:
    t = tipos_de(e, ctx)
    return bool(t) and t <= {"int", "double"}


def promovida(e, ctx) -> bool:
    """Uma conta sobre e muda-lhe o tipo? (char/bool -> int)
    print(c + 0) imprime 97, print(c) imprime 'a'."""
    return bool(tipos_de(e, ctx) & {"char", "bool", "string"})


# =====================================================================
# 3. Recolhas (TU) para os smells C5, C6, C7, C8, C9
# =====================================================================
# Os workers de deteção só veem UM nó (ver smell.py). Quando um smell
# precisa de saber algo sobre o programa todo (que nomes são usados, que
# blocos se repetem, ...), isso calcula-se UMA vez aqui, com uma TU
# (full_tdTU), e fica guardado no Contexto.
# É a "análise em duas fases" das fichas:
#     fase 1: recolher (aqui)      fase 2: consultar (smells_design.py)

# ---------------------------------------------------------------------
# C5: que literais estão no valor inicial de uma declaração?
# (int dias = 7; a declaração dá nome ao valor, por isso não é mágico.)
# Basta aplicar a TU à declaração inteira: numa declaração os literais só
# podem estar no valor inicial (o tipo e o nome são str, e o tamanho de um
# array é um int do Python, não um IntLit). Guarda-se o id() do literal.
# ---------------------------------------------------------------------

def _literal(n):
    match n:
        case IntLit() | FloatLit():
            return [id(n)]
        case _:
            falha()


def _literais_da_declaracao(n):
    match n:
        case VariableDeclaration() | ArrayDeclaration():
            return recolhe(_literal, n)
        case _:
            falha()


def numeros_em_declaracoes(prog) -> set[int]:
    return set(recolhe(_literais_da_declaracao, prog))


# ---------------------------------------------------------------------
# C7, fase 1: que nomes são referenciados?
# Política do catálogo: contam Ident, Index, e os alvos de Assignment,
# ArrayAssignment e Read. (Atribuir a uma variável conta como usá-la.)
# Nota: Index/Assignment/ArrayAssignment/Read têm o nome como str.
# ---------------------------------------------------------------------

def _uso(n):
    match n:
        case Ident(nome) | Index(nome, _) | Assignment(nome, _) \
                | ArrayAssignment(nome, _, _) | Read(nome):
            return [nome]
        case _:
            falha()


def nomes_usados(prog) -> set[str]:
    return set(recolhe(_uso, prog))


# ---------------------------------------------------------------------
# C6: que declarações são de um contador de for?  (guarda o id do objeto)
# Um nome é contador se for declarado ou atribuído no cabeçalho de um for:
#     for (int i = 0; ...)      ou      int i; for (i = 0; ...)
# Fica isenta a declaração (variável ou parâmetro) desse nome na MESMA
# função; um "int i" noutra função, ou global, não fica isento.
# Usa-se id() porque o worker de deteção só vê a declaração; os ids só
# servem durante a deteção (o detetar recalcula o contexto).
# ---------------------------------------------------------------------

def _contadores(no) -> set[str]:
    """Nomes usados como contador de um for dentro de no."""
    def worker(n):
        match n:
            case ForStatement(VariableDeclaration(_, nome, _), _, _, _) \
                    | ForStatement(Assignment(nome, _), _, _, _):
                return [nome]
            case _:
                falha()
    return set(recolhe(worker, no))


def _declaracao(n):
    match n:
        case VariableDeclaration(_, nome, _) | Parameter(_, nome):
            return [(nome, id(n))]
        case _:
            falha()


def declaracoes_contador(prog) -> set[int]:
    """ids das declarações cujo nome é contador de um for na mesma função."""
    def por_funcao(f):
        match f:
            case FunctionDefinition():
                nomes = _contadores(f)
                return [ident for nome, ident in recolhe(_declaracao, f) if nome in nomes]
            case _:
                falha()
    return set(recolhe(por_funcao, prog))


# ---------------------------------------------------------------------
# C9: quantas vezes aparece cada bloco (comparação estrutural exata)?
# As dataclasses não são hashable, por isso a chave é repr(bloco): é
# determinístico e mostra todos os campos, logo blocos iguais <=> mesma chave.
# ---------------------------------------------------------------------

def _bloco(n):
    match n:
        case Block(instrucoes) if len(instrucoes) >= MIN_INSTRUCOES:
            return [repr(n)]
        case _:
            falha()


def contagem_blocos(prog) -> Counter:
    return Counter(recolhe(_bloco, prog))


# ---------------------------------------------------------------------
# C9: que blocos são CÓPIAS a mais (os que contam como smell)?
# Regras:
#   - em cada grupo de blocos iguais, um é o original e não conta; as outras
#     cópias contam uma ocorrência cada. Duas cópias iguais -> 1 ocorrência.
#   - um bloco que está DENTRO de um bloco duplicado não conta à parte: se
#     A e B são iguais e ambos têm lá dentro o bloco C, há uma só
#     duplicação (B), e não duas (B e a segunda cópia de C).
#   - mas uma cópia de C fora de A e de B conta: é uma duplicação a mais.
#     Nesse caso o original de C é o que está dentro de A, por isso todas as
#     cópias soltas contam, estejam antes ou depois de A no código.
#   - se nenhuma cópia está dentro de outro duplicado, o original é a
#     primeira pela ordem da travessia (a ordem do código).
# Para saber se um bloco está dentro de outro é preciso ver os antecessores,
# por isso o worker usa o zipper (adhocTUZ, z.ancestor). Guarda-se o id()
# dos blocos que contam (como no C6: interessa ESTE bloco, não outro igual).
# ---------------------------------------------------------------------

def _duplicado(n, blocos) -> bool:
    return (isinstance(n, Block) and len(n.statements) >= MIN_INSTRUCOES
            and blocos[repr(n)] >= 2)


def copias_duplicadas(prog) -> set[int]:
    blocos = contagem_blocos(prog)

    def ocorrencia(n, z):
        """[(chave, id, está dentro de um bloco duplicado?)] para cada bloco duplicado."""
        if not _duplicado(n, blocos):
            falha()
        dentro = z.ancestor(lambda u: _duplicado(u.node(), blocos)) is not None
        return [(repr(n), id(n), dentro)]

    ocorrencias = recolhe_z(ocorrencia, prog)

    grupos = {}                           # chave -> [(id, dentro), ...] pela ordem do código
    for chave, ident, dentro in ocorrencias:
        grupos.setdefault(chave, []).append((ident, dentro))

    copias = set()
    for grupo in grupos.values():
        soltas = [ident for ident, dentro in grupo if not dentro]
        if any(dentro for _, dentro in grupo):
            copias.update(soltas)         # o original está dentro de outro duplicado
        else:
            copias.update(soltas[1:])     # o primeiro é o original
    return copias


# ---------------------------------------------------------------------
# C8: que nomes são variáveis/arrays globais?
# Uma declaração é global se não estiver dentro de nenhuma função: com o
# zipper, não tem nenhum antecessor FunctionDefinition (z.ancestor).
# ---------------------------------------------------------------------

def _global(n, z):
    match n:
        case VariableDeclaration(_, nome, _) | ArrayDeclaration(_, nome, _, _) \
                if z.ancestor(lambda u: isinstance(u.node(), FunctionDefinition)) is None:
            return [nome]
        case _:
            falha()


def nomes_globais(prog) -> set[str]:
    return set(recolhe_z(_global, prog))


# ---------------------------------------------------------------------
# 4. Contexto: o que se calcula uma vez por programa
# ---------------------------------------------------------------------

@dataclass
class Contexto:
    tipos: dict[str, set[str]]
    rng: random.Random = field(default_factory=random.Random)
    numeros_excluidos: set[int] = field(default_factory=set)   # C5: id() dos literais em declarações
    usados: set[str] = field(default_factory=set)              # C7: nomes usados no programa
    decl_for: set[int] = field(default_factory=set)            # C6: id() das declarações de contadores de for
    c9_copias: set[int] = field(default_factory=set)           # C9: id() dos blocos que são cópias a mais
    globais: set[str] = field(default_factory=set)             # C8: nomes das variáveis/arrays globais


def contexto(prog, seed=None) -> Contexto:
    return Contexto(
        tipos=tipos_declarados(prog),
        rng=random.Random(seed),
        numeros_excluidos=numeros_em_declaracoes(prog),
        usados=nomes_usados(prog),
        decl_for=declaracoes_contador(prog),
        c9_copias=copias_duplicadas(prog),
        globais=nomes_globais(prog),
    )


# ---------------------------------------------------------------------
# Usado pelas injeções: um nome seguro para usar onde o nó está
# ---------------------------------------------------------------------

def parametro_seguro(z, ctx, tipos=frozenset({"int", "char", "bool"})):
    """Um parâmetro da função onde o nó está (está sempre no âmbito), com um
    dos tipos indicados (por omissão int/char/bool), ou None."""
    f = z.ancestor(lambda u: isinstance(u.node(), FunctionDefinition))
    if f is None:
        return None
    nomes = [p.name for p in f.node().parameters
             if ctx.tipos.get(p.name) and ctx.tipos[p.name] <= tipos]
    return Ident(ctx.rng.choice(nomes)) if nomes else None

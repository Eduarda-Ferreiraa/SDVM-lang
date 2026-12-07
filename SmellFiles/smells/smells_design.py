# =====================================================================
# Smells de design: C1 .. C9  (só deteção: corrige=None, injeta=None)
# =====================================================================
# Cada smell é um deteta(n, ctx) -> bool sobre UM nó; quem percorre a
# árvore é o detecao.py (full_tdTU). Aqui devolve-se False nos nós que
# não interessam.
# As contagens (instruções, profundidade, operadores lógicos, parâmetros)
# vêm do metricas.py, para que o smell e a métrica reportada usem a mesma
# conta. O que precisa do programa todo (C5, C6, C7, C8, C9) foi recolhido
# antes, no contexto (analise.py, fase 1); aqui só se consulta (fase 2).

from projeto1.SDVM_lang.ParserFiles.parser.expressionParser import IntLit, FloatLit
from projeto1.SDVM_lang.ParserFiles.parser.declarations import (
    VariableDeclaration, ArrayDeclaration, Parameter, FunctionDefinition,
)
from projeto1.SDVM_lang.ParserFiles.parser.statements import Assignment, ArrayAssignment, Read
from projeto1.SDVM_lang.ParserFiles.parser.control_flow import (
    Block, IfStatement, WhileStatement, ForStatement,
)

from .smell import Smell
from .analise import falha, recolhe
from .metricas import contar_instrucoes, calcular_profundidade, contar_operadores_logicos, n_parametros

MAX_INSTRUCOES = 30            # C1: mais de 30 instruções
LIMITE_PARAMETROS = 4          # C2: 4 ou mais parâmetros
MAX_PROFUNDIDADE = 3           # C3: mais de 3 níveis (o SonarQube usa o mesmo limite)
MAX_OPERADORES_LOGICOS = 3     # C4: mais de 3 && / || (o SonarQube usa o mesmo limite)
NUMEROS_PERMITIDOS = (0, 1)    # C5: inclui 0.0 e 1.0; -1 é UnaryOp("-", IntLit(1)), logo também
LETRAS_CICLO = {"i", "j", "k"}  # C6: isentas quando são contador de um for


def nome_declarado(n):
    """Nome de uma variável, array ou parâmetro; None nos outros nós.
    (Nomes de funções ficam de fora: decisão do grupo.)  Usado em C6, C7, C8."""
    match n:
        case VariableDeclaration(_, nome, _) | ArrayDeclaration(_, nome, _, _) | Parameter(_, nome):
            return nome
        case _:
            return None


# ---------------- C1: função longa -----------------------------------
# Nº de instruções do corpo (o cabeçalho do for não conta à parte).

def deteta_funcao_longa(n, ctx):
    return isinstance(n, FunctionDefinition) and contar_instrucoes(n.body) > MAX_INSTRUCOES


# ---------------- C2: lista de parâmetros longa -----------------------

def deteta_muitos_parametros(n, ctx):
    return isinstance(n, FunctionDefinition) and n_parametros(n) >= LIMITE_PARAMETROS


# ---------------- C3: aninhamento profundo ---------------------------
# Profundidade máxima de if/while/for no corpo; um else if fica ao mesmo
# nível do if (é uma cadeia, não um aninhamento).

def deteta_aninhamento_profundo(n, ctx):
    return isinstance(n, FunctionDefinition) and calcular_profundidade(n.body) > MAX_PROFUNDIDADE


# ---------------- C4: condição complexa ------------------------------
# Nº de && / || na condição de um if, while ou for. Expressões fora de
# condições (atribuições, returns) não contam: o smell é sobre condições.

def deteta_condicao_complexa(n, ctx):
    match n:
        case IfStatement(cond, _, _) | WhileStatement(cond, _) | ForStatement(_, cond, _, _):
            return cond is not None and contar_operadores_logicos(cond) > MAX_OPERADORES_LOGICOS
        case _:
            return False


# ---------------- C5: números mágicos --------------------------------
# Cada literal numérico fora de NUMEROS_PERMITIDOS, exceto os que estão no
# valor inicial de uma declaração (int dias = 7; a declaração dá-lhe nome):
# ctx.numeros_excluidos, ver numeros_em_declaracoes em analise.py.

def deteta_numero_magico(n, ctx):
    match n:
        case IntLit(v) | FloatLit(v):
            return v not in NUMEROS_PERMITIDOS and id(n) not in ctx.numeros_excluidos
        case _:
            return False


# ---------------- C6: identificador curto -----------------------------
# Conta a declaração (variável, array ou parâmetro), não cada uso. Nome com
# 1 letra, exceto i/j/k que sejam contador de um for na mesma função
# (ctx.decl_for, ver declaracoes_contador em analise.py).

def deteta_identificador_curto(n, ctx):
    nome = nome_declarado(n)
    if nome is None or len(nome) != 1:
        return False
    return not (nome in LETRAS_CICLO and id(n) in ctx.decl_for)


# ---------------- C7: variável/parâmetro/array não usado --------------
# Fase 2: consulta o conjunto de nomes usados (ctx.usados, por nome, no
# programa todo). Só reporte.

def deteta_nao_usada(n, ctx):
    nome = nome_declarado(n)
    return nome is not None and nome not in ctx.usados


# ---------------- C8: estado global mutável --------------------------
# Uma ocorrência por FUNÇÃO que altera uma variável/array global
# (atribuição, atribuição a uma posição, ou read). Os nomes globais estão
# em ctx.globais (ver analise.py). Um nome declarado na função (parâmetro
# ou variável local) esconde o global, por isso não conta.
# Simplificação: conta-se por nome na função toda, não por bloco.

def _alterado(n):
    match n:
        case Assignment(nome, _) | ArrayAssignment(nome, _, _) | Read(nome):
            return [nome]
        case _:
            falha()


def _local(n):
    nome = nome_declarado(n)
    return [nome] if nome is not None else falha()


def globais_alterados(f, globais) -> set[str]:
    """Nomes globais que a função f altera (duas TU sobre a função)."""
    return (set(recolhe(_alterado, f)) & globais) - set(recolhe(_local, f))


def deteta_estado_global_mutavel(n, ctx):
    return isinstance(n, FunctionDefinition) and bool(globais_alterados(n, ctx.globais))


# ---------------- C9: código duplicado --------------------------------
# Bloco com >= MIN_INSTRUCOES instruções (analise.py) que é uma CÓPIA A
# MAIS de outro igual (igualdade estrutural exata). O original não conta:
# duas cópias iguais -> 1 ocorrência. Um bloco dentro de um bloco duplicado
# não conta à parte. As regras completas estão em copias_duplicadas
# (analise.py); aqui só se consulta o resultado (ctx.c9_copias).

def deteta_codigo_duplicado(n, ctx):
    return isinstance(n, Block) and id(n) in ctx.c9_copias


SMELLS = [
    Smell("C1", "função longa",          deteta_funcao_longa,          None, None, 20),
    Smell("C2", "muitos parâmetros",     deteta_muitos_parametros,     None, None, 10),
    Smell("C3", "aninhamento profundo",  deteta_aninhamento_profundo,  None, None, 15),
    Smell("C4", "condição complexa",     deteta_condicao_complexa,     None, None, 10),
    Smell("C5", "números mágicos",       deteta_numero_magico,         None, None, 5),
    Smell("C6", "identificador curto",   deteta_identificador_curto,   None, None, 2),
    Smell("C7", "variável não usada",    deteta_nao_usada,             None, None, 3),
    Smell("C8", "estado global mutável", deteta_estado_global_mutavel, None, None, 15),
    Smell("C9", "código duplicado",      deteta_codigo_duplicado,      None, None, 30),
]

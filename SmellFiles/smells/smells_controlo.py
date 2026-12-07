from projeto1.SDVM_lang.ParserFiles.parser.control_flow import (
    Block, IfStatement, WhileStatement,
)

from projeto1.SDVM_lang.ParserFiles.parser.expressionParser import (
    BoolLit, IntLit, LessThan, UnaryOp, And, Ident,
)

from projeto1.SDVM_lang.ParserFiles.parser.declarations import (
    FunctionDefinition, VariableDeclaration, ArrayDeclaration,
)

from projeto1.SDVM_lang.ParserFiles.parser.statements import (
    Assignment, Print, Return, Break, Continue,
)
from .smell import Smell
from .analise import (
    falha, puro, eh_booleana, pai, se_aplica
)

# ----------------B1: condição constante ---------------------------

def deteta_cond_const(n, ctx):
    return se_aplica(corrige_cond_const, n, ctx)

def corrige_cond_const(n, ctx):
    match n:
        case IfStatement(BoolLit(True), then_branch, else_branch):
            return then_branch
        case IfStatement(BoolLit(False), then_branch, else_branch):
            return else_branch if else_branch is not None else Block([])                       
        case WhileStatement(BoolLit(False), body):
            return Block([])
        case _:
            falha()


def injeta_cond_const(n, z, ctx):
    p = pai(z)
    # n.statements contém a lista de atributos do bloco -> not n.statements é True quando o bloco é vazio
    # não podemos substituir o corpo principal de uma função nem injetar em blocos vazios
    if not isinstance(n, Block) or not n.statements or isinstance(p, FunctionDefinition):
        falha()

    # evita dangling else: não mete um if dentro do ramo de outro if que já tenha else
    if isinstance(p, IfStatement) and p.else_branch is not None:
        falha()

    return ctx.rng.choice([
        IfStatement(BoolLit(True), n, None),
        IfStatement(BoolLit(False), Block([]), n),
    ])

# ---------------- B2: ramos iguais e ambos não vazios ---------------------------

def deteta_ramos_iguais(n, ctx):
    match n:
        case IfStatement(condicao, then_branch, else_branch) if (
            else_branch is not None
            and then_branch != Block([]) # evita que entre no B3
            and then_branch == else_branch
        ):
            return True
        case _:
            return False

def corrige_ramos_iguais(n, ctx):
    match n:
        case IfStatement(condicao, then_branch, else_branch) if (
            else_branch is not None
            and then_branch != Block([])
            and then_branch == else_branch
            and puro(condicao)
        ):
            return then_branch
        case _:
            falha()

def injeta_ramos_iguais(n, z, ctx):
    p = pai(z)

    # não podemos substituir o corpo principal de uma função por um IfStatement
    if not isinstance(n, Block) or n == Block([]) or isinstance(p, FunctionDefinition):
        falha()

    # evita dangling else: não mete um if dentro do ramo de outro if que já tenha else
    if isinstance(p, IfStatement) and p.else_branch is not None:
        falha()

    cond = LessThan(IntLit(0), IntLit(1)) # expressão que é sempre verdade (0<1) - não ativa o A6 nem o B1
    return IfStatement(cond, n, n)

# ---------------- B3: ramos then vazio (inclui caso de serem ambos vazios) ---------------------------

def nega(cond): # simplifica !(!x) para x
    match cond:
        case UnaryOp("!", inner):
            return inner
        case _:
            return UnaryOp("!", cond)


def deteta_empy_then(n, ctx):
    match n:
        case IfStatement(condicao, Block([]), else_branch) if not isinstance(condicao, BoolLit): # ignora o caso de serem condições constantes (B1)
            return True
        case _:
            return False

def corrige_empty_then(n, ctx):
    match n:
        # vamos ter de verificar se não são condições constantes para não entrar no B1
        
        # 1º caso: sem else ou com else também vazio -> remove o if se a condição for pura
        case IfStatement(condicao, Block([]), else_branch) if (
            not isinstance(condicao, BoolLit)
            and (else_branch is None or else_branch == Block([]))
            and puro(condicao)
        ):
            return Block([])
            
        # 2º caso: else não vazio -> nega a condição e passa o else para o then
        case IfStatement(condicao, Block([]), else_branch) if (
            not isinstance(condicao, BoolLit)
            and else_branch is not None
            and else_branch != Block([])
        ):
            novo_then = else_branch if isinstance(else_branch, Block) else Block([else_branch])
            # se o then já vier com {} fica igual, senao temos de o meter dentro de chavetas
            return IfStatement(nega(condicao), novo_then, None)
            
        case _:
            falha()
            
def injeta_empy_then(n, z, ctx):
    match n:
        case IfStatement(condicao, Block() as then_branch, None) if(
            then_branch != Block([]) 
            and eh_booleana(condicao, ctx)
            and not isinstance(condicao, UnaryOp)
        ):
            return IfStatement(UnaryOp("!", condicao), Block([]), then_branch)
        case _:
            falha()

# ---------------- B4: ramos else vazio ---------------------------

def deteta_empy_else(n, ctx):
    return se_aplica(corrige_empty_else, n, ctx)

def corrige_empty_else(n, ctx):
    # Nota: se este if estiver no ramo then de um if exterior com else, o prettyPrinter
    # envolve-o em { } para evitar dangling else (preserva a semântica, mas altera a AST no re-parse).
    match n:
        case IfStatement(condicao, then_branch, Block([])) if(
            not isinstance(condicao, BoolLit)
            and then_branch != Block([]) # ignora o caso de serem condições constantes (B1) ou ambos vazios (B3)
        ):
            return IfStatement(condicao, then_branch, None)
        case _:
            falha()

def injeta_empy_else(n, z, ctx):
    match n:
        case IfStatement(condicao, then_branch, None) if not isinstance(condicao, BoolLit) and isinstance(then_branch, Block) and then_branch != Block([]):
            return IfStatement(condicao,then_branch, Block([]))
        case _:
            falha()

# ---------------- B5: ramos booleanos ---------------------------

# para os casos em que temos {return x;} dentro de chavetas
def unica_instr(ramo):
    match ramo:
        case Block([stmt]):
            return stmt
        case _:
            return ramo

def deteta_ramos_bool(n, ctx):
    return se_aplica(corrige_ramos_bool, n, ctx)

def corrige_ramos_bool(n, ctx):
    match n:
        case IfStatement(condicao, then_branch, else_branch) if (
            not isinstance(condicao, BoolLit)
            and else_branch is not None
            and eh_booleana(condicao, ctx)
        ):
            match (unica_instr(then_branch), unica_instr(else_branch)):
                case (Return(BoolLit(b1)), Return(BoolLit(b2))) if b1 != b2:
                    return Return(condicao if b1 else nega(condicao))
                case (Assignment(v1, BoolLit(b1)), Assignment(v2, BoolLit(b2))) if b1 != b2 and v1 == v2:
                    return Assignment(v1, condicao if b1 else nega(condicao))
                case _:
                    falha()
        case _:
            falha()

def injeta_ramos_bool(n, z, ctx):
    match n:
        case Return(exp) if not isinstance(exp, BoolLit) and eh_booleana(exp, ctx):
            return IfStatement(exp, Block([Return(BoolLit(True))]), Block([Return(BoolLit(False))]))
        case Assignment(v, exp) if not isinstance(exp, BoolLit) and eh_booleana(exp, ctx):
            return IfStatement(exp, Block([Assignment(v, BoolLit(True))]), Block([Assignment(v, BoolLit(False))]))
        case _:
            falha()

# ---------------- B6: if redundante ---------------------------

def deteta_if_redundante(n, ctx):
    return se_aplica(corrige_if_redundante, n, ctx)

def corrige_if_redundante(n, ctx):
    match n:
        case IfStatement(condicao, then_branch, None) if not isinstance(condicao, BoolLit):
            match unica_instr(then_branch):
                case IfStatement(condicao2, then2, None) if not isinstance(condicao2, BoolLit):
                    return IfStatement(And(condicao,condicao2), then2, None)
                case _:
                    falha()
        case _:
            falha()

def injeta_if_redundante(n, z, ctx):
    p = pai(z)
    if isinstance(p, IfStatement) and p.else_branch is not None:
        falha()
    match n:
        case IfStatement(And(c1, c2), then, None) if not isinstance(c1, BoolLit) and not isinstance(c2, BoolLit): # para não injetarmos B1
            return IfStatement(c1, Block([IfStatement(c2, then, None)]), None)
        case _:
            falha()

# ---------------- B7: bloco redundante ---------------------------

DECLS = (VariableDeclaration, ArrayDeclaration)

def sem_declaracoes(bloco):
    match bloco:
        case Block(stmts):
            return not any(isinstance(s, DECLS) for s in stmts) # true se nenhuma for declaração -> podemos tirar chavetas
        case _:
            return False

def deteta_bloco_redundante(n, ctx):
    return se_aplica(corrige_bloco_redundante, n, ctx)

def corrige_bloco_redundante(n, ctx):
    match n:
        case Block(stmts):
            novos = []
            mudou = False
            for s in stmts:
                if isinstance(s, Block) and sem_declaracoes(s):
                    match s:
                        case Block(inner):
                            novos.extend(inner)
                            mudou = True
                else:
                    novos.append(s)
            if not mudou:
                falha()
            return Block(novos)
        case _:
            falha()

def injeta_bloco_redundante(n, z, ctx):
    match n:
        case Block(stmts):
            for i, s in enumerate(stmts): # todas as instruções com índice i e instrução s
                if not isinstance(s, (*DECLS, Block)):
                    novos = list(stmts)
                    novos[i] = Block([s])
                    return Block(novos)
            falha()
        case _:
            falha()

# ---------------- B8: código inalcançável ---------------------------

SALTOS = (Return, Break, Continue)

def deteta_codigo_inalcancavel(n, ctx):
    return se_aplica(corrige_codigo_inalcancavel, n, ctx)

def corrige_codigo_inalcancavel(n, ctx):
    match n:
        case Block(stmts): # detetar blocos
            for i in range(len(stmts) - 1):  # percorre todas as instruções a ver se há código inalcansavel
                if isinstance(stmts[i], SALTOS):  # se houver um salto antes de acabar o bloco entao depois dele tem codigo que nunca é executado
                    return Block(stmts[:i + 1]) # fica só com tudo desde o inicio até à instrução i inclusive -> se o salto for a ultima instrucao entao nao ha nada depois dele
            falha()
        case _:
            falha()

def injeta_codigo_inalcancavel(n, z, ctx):
    match n:
        case Block(stmts) if len(stmts) >= 1 and isinstance(stmts[-1], SALTOS):
            for i in range(len(stmts) - 1): # para não injetar o smell 2x no mesmo bloco senao nao conta
                if isinstance(stmts[i], SALTOS):
                    falha()
            return Block(stmts + [Print(IntLit(0))]) # colocar algo depois do salto
        case _:
            falha()

# ---------------- B9: auto-atribuição ---------------------------
def deteta_auto_atribuicao(n, ctx):
    return se_aplica(corrige_auto_atribuicao, n, ctx)

def corrige_auto_atribuicao(n, ctx):
    match n:
        case Assignment(str() as nome, Ident(v)) if nome == v:
            return Block([])
        case Assignment(target, value) if not isinstance(target, str) and target == value and puro(target):
            return Block([])
        case _:
            falha()

def injeta_auto_atribuicao(n, z, ctx):
    match n:
        case Block(stmts): # só injetar dentro de um bloco
            for i, s in enumerate(stmts): # percorre cada instrução do bloco juntamente com a sua posição no bloco
                match s: # procura uma declaração (ex: int x = 0;) OU uma atribuição (ex: x = 5;) -> garante que a variável já existe
                    case VariableDeclaration(_, nome, _) | Assignment(str() as nome, _):
                        novos = list(stmts) # cópia da lista de instruções para não estragar a AST
                        novos.insert(i + 1, Assignment(nome, Ident(nome))) # insere nome=nome logo a seguir à declaração (posição i+1) -> não cria código morto porque não é um return/break
                        return Block(novos)
            falha()
        case _:
            falha()

# ---------------- B10: condição negada com else ---------------------------

def deteta_cond_negada_else(n, ctx):
    return se_aplica(corrige_cond_negada_else, n, ctx)

def corrige_cond_negada_else(n, ctx):
    match n:
        case IfStatement(UnaryOp("!", inner), then_branch, else_branch) if (
            not isinstance(inner, BoolLit)
            and not (isinstance(inner, UnaryOp) and inner.op == "!")   # !!c é um A5, não um B10
            and else_branch is not None
            and then_branch != Block([])
            and else_branch != Block([])
        ):
            novo_then = else_branch if isinstance(else_branch, Block) else Block([else_branch]) # caso o else não tenha chavetas tem de passar a ter
            return IfStatement(inner, novo_then, then_branch)
        case _:
            falha()

def injeta_cond_negada_else(n, z, ctx):
    match n:
        # procura no programa um IfStatement que já exista, que tenha os dois ramos (then e else com chavetas e não vazios) e cuja condição não esteja negada
        case IfStatement(cond, Block() as then_branch, Block() as else_branch) if (
            not isinstance(cond, BoolLit)
            and eh_booleana(cond, ctx)
            and then_branch != Block([])
            and else_branch != Block([])
            and not (isinstance(cond, UnaryOp) and cond.op == "!")
        ):
            return IfStatement(UnaryOp("!", cond), else_branch, then_branch)
        case _:
            falha()

# ---------------- catálogo deste grupo -------------------------------

SMELLS = [
    Smell("B1", "condição constante", deteta_cond_const, corrige_cond_const, injeta_cond_const, 3),
    Smell("B2", "ramos iguais", deteta_ramos_iguais, corrige_ramos_iguais, injeta_ramos_iguais, 3),
    Smell("B3", "then vazio", deteta_empy_then, corrige_empty_then, injeta_empy_then, 2),
    Smell("B4", "else vazio", deteta_empy_else, corrige_empty_else, injeta_empy_else, 1),
    Smell("B5", "retorno booleano redundante", deteta_ramos_bool, corrige_ramos_bool, injeta_ramos_bool, 2),
    Smell("B6", "ifs aninhados colapsáveis", deteta_if_redundante, corrige_if_redundante, injeta_if_redundante, 2),
    Smell("B7", "bloco redundante", deteta_bloco_redundante, corrige_bloco_redundante, injeta_bloco_redundante, 1),
    Smell("B8", "código morto", deteta_codigo_inalcancavel, corrige_codigo_inalcancavel, injeta_codigo_inalcancavel, 3),
    Smell("B9", "auto-atribuição", deteta_auto_atribuicao, corrige_auto_atribuicao, injeta_auto_atribuicao, 1),
    Smell("B10", "condição negada com else", deteta_cond_negada_else, corrige_cond_negada_else, injeta_cond_negada_else, 2),
]
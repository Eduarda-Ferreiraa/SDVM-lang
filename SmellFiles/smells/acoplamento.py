
from projeto1.SDVM_lang.ParserFiles.parser.expressionParser import FuncCall
from projeto1.SDVM_lang.ParserFiles.parser.statements import Return

from .analise import falha, recolhe
from .metricas import uma_funcao


def recolher_funcoes(prog):
    """Todas as FunctionDefinition do programa (TU; o worker é o do NOF)."""
    return recolhe(uma_funcao, prog)


def recolher_chamadas(funcao):
    def worker(n):
        match n:
            case FuncCall(nome, _):
                return [nome]
            case _:
                falha()

    return recolhe(worker, funcao.body)


def recolher_returns(funcao):
    def worker(n):
        match n:
            case Return():
                return [n]
            case _:
                falha()

    return recolhe(worker, funcao.body)


def fan_out(prog):
    funcoes = recolher_funcoes(prog)
    nomes = {f.name for f in funcoes}

    return {
        f.name: len(set(recolher_chamadas(f)) & nomes)
        for f in funcoes
    }


def fan_in(prog):
    funcoes = recolher_funcoes(prog)
    nomes = {f.name for f in funcoes}

    resultado = {f.name: 0 for f in funcoes}       # pela ordem do programa

    for f in funcoes:
        chamadas = set(recolher_chamadas(f)) & nomes

        for nome in chamadas:
            resultado[nome] += 1

    return resultado


def return_points(prog):
    return {
        f.name: len(recolher_returns(f))
        for f in recolher_funcoes(prog)
    }

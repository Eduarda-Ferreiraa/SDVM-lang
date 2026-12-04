
from projeto1.SDVM_lang.ParserFiles.parser.parser import program

from projeto1.SDVM_lang.SmellFiles.smells.divida import (
    classificar_racio,
    resumo_td,
    td_por_grupo,
    td_por_funcao,
    prioridade_smells,
)


def testar_classificacoes():
    casos = [
        (0.00, "A"),
        (0.05, "A"),
        (0.051, "B"),
        (0.10, "B"),
        (0.101, "C"),
        (0.20, "C"),
        (0.201, "D"),
        (0.50, "D"),
        (0.501, "E"),
        (1.00, "E"),
    ]

    for racio, esperado in casos:
        obtido = classificar_racio(racio)

        print(f"Racio {racio}: {obtido}")
        assert obtido == esperado


def testar_programa_vazio():
    ast = program.parse("")

    resumo = resumo_td(ast)

    assert resumo["min"] == 0
    assert resumo["h"] == 0
    assert resumo["eur"] == 0
    assert resumo["classificacao"] == "A"
    assert resumo["total_smells"] == 0

    assert td_por_funcao(ast) == []
    assert prioridade_smells(ast) == []

    grupos = td_por_grupo(ast)

    for grupo in ("A", "B", "C"):
        assert grupos[grupo]["td_min"] == 0

    print("Programa vazio: OK")



def testar_td_por_funcao():
    codigo = """
    void primeira() {
        print(42);
    }

    void segunda() {
        print(0);
    }
    """

    ast = program.parse(codigo)
    resultado = td_por_funcao(ast)

    print("TD por funcao:", resultado)

    por_nome = {item["funcao"]: item for item in resultado}

    assert "primeira" in por_nome
    assert "segunda" in por_nome

    assert por_nome["primeira"]["td_min"] == 5
    assert por_nome["segunda"]["td_min"] == 0

    print("TD por funcao: OK")



def testar_grupos_e_prioridades():
    codigo = """
    void primeira() {
        print(42);
    }

    void segunda() {
        print(0);
    }
    """

    ast = program.parse(codigo)

    grupos = td_por_grupo(ast)

    print("TD por grupo:", grupos)

    assert grupos["A"]["td_min"] == 0
    assert grupos["B"]["td_min"] == 0
    assert grupos["C"]["td_min"] == 5
    assert grupos["C"]["ocorrencias"] == 1

    prioridades = prioridade_smells(ast)

    print("Prioridades:", prioridades)

    assert len(prioridades) == 1
    assert prioridades[0]["codigo"] == "C5"
    assert prioridades[0]["td_min"] == 5

    resumo = resumo_td(ast)

    assert resumo["min"] == 5
    assert resumo["total_smells"] == 1

    print("Grupos e prioridades: OK")



def testar_varias_ocorrencias():
    codigo = """
    void primeira() {
        print(42);
        print(50);
    }

    void segunda() {
        print(37);
    }
    """

    ast = program.parse(codigo)

    resumo = resumo_td(ast)
    grupos = td_por_grupo(ast)
    funcoes = td_por_funcao(ast)
    prioridades = prioridade_smells(ast)

    por_nome = {item["funcao"]: item for item in funcoes}

    assert resumo["total_smells"] == 3
    assert resumo["min"] == 15

    assert grupos["C"]["ocorrencias"] == 3
    assert grupos["C"]["td_min"] == 15

    assert por_nome["primeira"]["td_min"] == 10
    assert por_nome["segunda"]["td_min"] == 5

    assert prioridades[0]["codigo"] == "C5"
    assert prioridades[0]["ocorrencias"] == 3
    assert prioridades[0]["td_min"] == 15

    print("Varias ocorrencias: OK")



def testar_tres_grupos():
    codigo = """
    void funcao_a(int numero) {
        print(numero + 0);
}

    void funcao_b() {
        if (true) {
            print(0);
        }
    }

    void funcao_c() {
        print(42);
    }
    """

    ast = program.parse(codigo)

    grupos = td_por_grupo(ast)
    resumo = resumo_td(ast)
    funcoes = td_por_funcao(ast)

    por_nome = {item["funcao"]: item for item in funcoes}

    print("Grupos:", grupos)
    print("Total:", resumo["min"])
    print("TD por funcao:", por_nome)

    assert grupos["A"]["td_min"] == 1
    assert grupos["B"]["td_min"] == 3
    assert grupos["C"]["td_min"] == 5

    assert resumo["min"] == 9
    assert resumo["total_smells"] == 3

    assert por_nome["funcao_a"]["td_min"] == 1
    assert por_nome["funcao_b"]["td_min"] == 3
    assert por_nome["funcao_c"]["td_min"] == 5

    print("Tres grupos: OK")

if __name__ == "__main__":
    testar_classificacoes()
    testar_programa_vazio()
    testar_td_por_funcao()
    testar_grupos_e_prioridades()
    testar_varias_ocorrencias()
    testar_tres_grupos()

    print("Todos os testes de TD passaram!")
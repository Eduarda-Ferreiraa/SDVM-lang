
from projeto1.SDVM_lang.ParserFiles.parser.parser import program
from projeto1.SDVM_lang.SmellFiles.smells.acoplamento import (
    fan_in,
    fan_out,
    return_points,
)


def testar_acoplamento():
    codigo = """
    int auxiliar() {
        return 10;
    }

    int recursiva(int n) {
        if (n <= 0) {
            return 0;
        }
        return recursiva(n - 1);
    }

    void principal() {
        print(auxiliar());
        print(auxiliar());
        print(recursiva(3));
    }

    void vazia() {
        print(1);
    }
    """

    ast = program.parse(codigo)

    assert fan_in(ast) == {
        "auxiliar": 1,
        "recursiva": 2,
        "principal": 0,
        "vazia": 0,
    }

    assert fan_out(ast) == {
        "auxiliar": 0,
        "recursiva": 1,
        "principal": 2,
        "vazia": 0,
    }

    assert return_points(ast) == {
        "auxiliar": 1,
        "recursiva": 2,
        "principal": 0,
        "vazia": 0,
    }


def testar_programa_sem_funcoes():
    ast = program.parse("int x = 5;")

    assert fan_in(ast) == {}
    assert fan_out(ast) == {}
    assert return_points(ast) == {}


if __name__ == "__main__":
    testar_acoplamento()
    testar_programa_sem_funcoes()

    print("Todos os testes de acoplamento passaram!")

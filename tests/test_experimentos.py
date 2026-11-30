"""Testes do script de experimentos (com o plano reduzido)."""

import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

# Permite executar os testes a partir da raiz do projeto.
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "experiments"))

import executar_experimentos as exp  # noqa: E402
from src.modelo import Arquivo, Instancia  # noqa: E402


def executar(*argumentos):
    """Roda o script sem poluir a saída dos testes; devolve (código, texto)."""
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        codigo = exp.principal(list(argumentos))
    return codigo, saida.getvalue()


def ler(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sem_tempos(linhas):
    return [{k: v for k, v in l.items() if not k.startswith("tempo")} for l in linhas]


class TestMedir(unittest.TestCase):
    def test_mediana_e_ultimo_resultado(self):
        tempos = iter([5.0, 1.0, 3.0])

        def falso(instancia):
            return SimpleNamespace(tempo=next(tempos))

        resultado, medidos = exp.medir(falso, None, 3)
        self.assertEqual(medidos, [5.0, 1.0, 3.0])
        self.assertEqual(resultado.tempo, 3.0)


class TestConferencias(unittest.TestCase):
    INSTANCIA = Instancia([Arquivo("a", 1, 10)], 5)

    def falso(self, valor):
        return lambda instancia: SimpleNamespace(
            importancia_total=valor, espaco_usado=1, tempo=0.001
        )

    def rodar(self, algoritmos):
        return exp._rodar("teste", "uniforme", self.INSTANCIA, 0.5, 0, 1, algoritmos, 1)

    def test_forca_bruta_e_pd_discordando_interrompe(self):
        with self.assertRaises(exp.ErroExperimento):
            self.rodar([(exp.NOME_FB, self.falso(10)), (exp.NOME_PD, self.falso(11))])

    def test_guloso_acima_do_otimo_interrompe(self):
        with self.assertRaises(exp.ErroExperimento):
            self.rodar([(exp.NOME_PD, self.falso(10)), (exp.NOME_GULOSO, self.falso(11))])

    def test_resultados_coerentes_geram_uma_linha_por_algoritmo(self):
        linhas = self.rodar([(exp.NOME_PD, self.falso(10)), (exp.NOME_GULOSO, self.falso(9))])
        self.assertEqual([l["algoritmo"] for l in linhas], [exp.NOME_PD, exp.NOME_GULOSO])
        self.assertEqual({l["otimo"] for l in linhas}, {10})


class TestPlanoReduzido(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.saida = Path(cls._tmp.name)
        cls.codigo, cls.texto = executar("--rapido", "--saida", str(cls.saida))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_gera_os_arquivos(self):
        self.assertEqual(self.codigo, 0)
        nomes = sorted(p.name for p in self.saida.iterdir())
        self.assertEqual(nomes, ["ambiente.txt", *sorted(exp.ARQUIVOS_SAIDA.values())])
        self.assertIn("Concluído", self.texto)

    def test_cabecalho_e_quantidade_de_linhas(self):
        esperado = {"exp1": 36, "exp2": 16, "exp3": 4, "exp4": 48}
        for chave, quantidade in esperado.items():
            caminho = self.saida / exp.ARQUIVOS_SAIDA[chave]
            with open(caminho, encoding="utf-8") as f:
                self.assertEqual(f.readline().strip().split(","), list(exp.CAMPOS))
            self.assertEqual(len(ler(caminho)), quantidade, chave)

    def test_valores_coerentes_no_experimento_1(self):
        for l in ler(self.saida / exp.ARQUIVOS_SAIDA["exp1"]):
            self.assertLessEqual(int(l["espaco_usado"]), int(l["capacidade"]))
            self.assertTrue(l["otimo"])
            if l["algoritmo"] == exp.NOME_GULOSO:
                self.assertLessEqual(int(l["importancia"]), int(l["otimo"]))
            else:
                self.assertEqual(int(l["importancia"]), int(l["otimo"]))
            self.assertGreaterEqual(float(l["tempo_s"]), float(l["tempo_min_s"]))

    def test_experimento_3_so_tem_guloso_e_nao_tem_otimo(self):
        linhas = ler(self.saida / exp.ARQUIVOS_SAIDA["exp3"])
        self.assertEqual({l["algoritmo"] for l in linhas}, {exp.NOME_GULOSO})
        self.assertEqual({l["otimo"] for l in linhas}, {""})

    def test_experimento_2_tem_as_duas_variacoes(self):
        linhas = ler(self.saida / exp.ARQUIVOS_SAIDA["exp2"])
        self.assertEqual({l["experimento"] for l in linhas}, {"2a_varia_n", "2b_varia_c"})
        a = [l for l in linhas if l["experimento"] == "2a_varia_n"]
        self.assertEqual({l["capacidade"] for l in a}, {"300"})
        b = [l for l in linhas if l["experimento"] == "2b_varia_c"]
        self.assertEqual({l["n"] for l in b}, {"50"})

    def test_experimento_4_cobre_os_tres_perfis(self):
        linhas = ler(self.saida / exp.ARQUIVOS_SAIDA["exp4"])
        self.assertEqual({l["perfil"] for l in linhas}, set(exp.PERFIS))

    def test_ambiente(self):
        texto = (self.saida / "ambiente.txt").read_text(encoding="utf-8")
        for trecho in ("Python:", "Sistema:", "Medições por execução: 3", "reduzido"):
            self.assertIn(trecho, texto)


class TestOpcoes(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.saida = Path(self._tmp.name)

    def test_reproduzivel_exceto_pelos_tempos(self):
        executar("--rapido", "--exp", "1", "4", "--saida", str(self.saida / "a"))
        executar("--rapido", "--exp", "1", "4", "--saida", str(self.saida / "b"))
        for chave in ("exp1", "exp4"):
            nome = exp.ARQUIVOS_SAIDA[chave]
            self.assertEqual(sem_tempos(ler(self.saida / "a" / nome)),
                             sem_tempos(ler(self.saida / "b" / nome)))

    def test_semente_diferente_muda_as_instancias(self):
        executar("--rapido", "--exp", "3", "--saida", str(self.saida / "a"))
        executar("--rapido", "--exp", "3", "--semente", "7", "--saida", str(self.saida / "b"))
        nome = exp.ARQUIVOS_SAIDA["exp3"]
        self.assertNotEqual(sem_tempos(ler(self.saida / "a" / nome)),
                            sem_tempos(ler(self.saida / "b" / nome)))

    def test_selecao_de_experimentos(self):
        executar("--rapido", "--exp", "3", "--saida", str(self.saida))
        nomes = sorted(p.name for p in self.saida.iterdir())
        self.assertEqual(nomes, ["ambiente.txt", exp.ARQUIVOS_SAIDA["exp3"]])

    def test_medicoes_invalidas(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            executar("--rapido", "--medicoes", "0", "--saida", str(self.saida))


if __name__ == "__main__":
    unittest.main()
"""Testes do gerador de tabelas e gráficos."""

import contextlib
import csv
import importlib.util
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

# Permite executar os testes a partir da raiz do projeto.
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "experiments"))

import executar_experimentos as exp  # noqa: E402
import gerar_tabelas_graficos as tg  # noqa: E402

TEM_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None


def linha(experimento, algoritmo, n, tempo_ms, capacidade=100, fracao=0.5, repeticao=0,
          perfil="uniforme", importancia=10, otimo=""):
    return {
        "experimento": experimento, "algoritmo": algoritmo, "perfil": perfil, "n": n,
        "fracao": fracao, "capacidade": capacidade, "repeticao": repeticao, "semente": 1,
        "importancia": importancia, "otimo": otimo, "espaco_usado": 1,
        "tempo_s": f"{tempo_ms / 1000:.9f}", "tempo_min_s": f"{tempo_ms / 1000:.9f}",
    }


def gravar(pasta: Path, nome: str, linhas):
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / nome, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=exp.CAMPOS)
        w.writeheader()
        w.writerows(linhas)


def executar(*argumentos):
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        codigo = tg.principal(list(argumentos))
    return codigo, saida.getvalue()


class TestFormatacao(unittest.TestCase):
    def test_formato_brasileiro(self):
        self.assertEqual(tg.formatar(1234567.891, 2, True), "1.234.567,89")
        self.assertEqual(tg.formatar(0.5, 3, True), "0,500")
        self.assertEqual(tg.formatar(-1234.5, 1, True), "-1.234,5")
        self.assertEqual(tg.formatar(100000, None, True), "100.000")
        self.assertEqual(tg.formatar("uniforme", None, True), "uniforme")
        self.assertEqual(tg.formatar(None, 2, True), "-")

    def test_formato_csv_usa_ponto_e_nao_agrupa(self):
        self.assertEqual(tg.formatar(1234.5, 1, False), "1234.5")
        self.assertEqual(tg.formatar(100000, None, False), "100000")
        self.assertEqual(tg.formatar(None, 2, False), "")


class TestAgregacao(unittest.TestCase):
    def test_media_tempo_ms_por_n(self):
        linhas = [
            {**linha("x", "A", 10, 2.0), "tempo_s": 0.002},
            {**linha("x", "A", 10, 4.0), "tempo_s": 0.004},
            {**linha("x", "A", 20, 10.0), "tempo_s": 0.010},
        ]
        media = tg.media_tempo_ms(linhas, lambda l: True, lambda l: l["n"])
        self.assertAlmostEqual(media[10], 3.0)
        self.assertAlmostEqual(media[20], 10.0)

    def test_perda_do_guloso(self):
        linhas = [
            {**linha("x", tg.NOME_GULOSO, 10, 1, importancia=60, otimo=90), "otimo": 90, "importancia": 60},
            {**linha("x", tg.NOME_PD, 10, 1, importancia=90, otimo=90), "otimo": 90, "importancia": 90},
        ]
        perdas = tg.perdas_percentuais(linhas)
        self.assertEqual(len(perdas), 1)  # só o Guloso entra
        self.assertAlmostEqual(perdas[0]["perda"], 100 / 3)  # exemplo da seção 3.6

    def test_razoes(self):
        self.assertEqual(tg._razoes({1: 2.0, 2: 6.0, 3: 12.0}), [None, 3.0, 2.0])
        self.assertEqual(tg._esperadas([10, 12], lambda n: 2.0 ** n), [None, 4.0])


class TestTabelasComDadosConhecidos(unittest.TestCase):
    def test_tabela_de_crescimento(self):
        linhas = []
        for n, fb in ((10, 1.0), (12, 4.0), (14, 16.0)):
            linhas += [
                {**linha("e1", tg.NOME_FB, n, fb), "tempo_s": fb / 1000},
                {**linha("e1", tg.NOME_PD, n, 0.5), "tempo_s": 0.0005},
                {**linha("e1", tg.NOME_GULOSO, n, 0.01), "tempo_s": 0.00001},
            ]
        t = tg.tabela_crescimento_n(linhas)
        self.assertEqual([l[0] for l in t.linhas], [10, 12, 14])
        self.assertEqual([l[1] for l in t.linhas], [1.0, 4.0, 16.0])
        self.assertEqual([l[4] for l in t.linhas], [None, 4.0, 4.0])  # razão medida
        self.assertEqual([l[5] for l in t.linhas], [None, 4.0, 4.0])  # razão esperada
        self.assertEqual(len(t.cabecalho), len(t.linhas[0]))

    def test_tabela_do_guloso_usa_n_log_n(self):
        linhas = [
            {**linha("e3", tg.NOME_GULOSO, n, ms), "tempo_s": ms / 1000}
            for n, ms in ((1000, 1.0), (2000, 2.2))
        ]
        t = tg.tabela_guloso_escala(linhas)
        esperada = (2000 * math.log2(2000)) / (1000 * math.log2(1000))
        self.assertAlmostEqual(t.linhas[1][4], esperada)
        self.assertAlmostEqual(t.linhas[1][3], 2.2)
        self.assertAlmostEqual(t.linhas[0][2], 1.0 * 1e6 / (1000 * math.log2(1000)))

    def test_tabela_de_qualidade(self):
        linhas = []
        for rep, (g, otimo) in enumerate(((60, 100), (100, 100), (90, 100), (100, 100))):
            linhas.append({**linha("e4", tg.NOME_GULOSO, 50, 1, repeticao=rep), "importancia": g, "otimo": otimo})
            linhas.append({**linha("e4", tg.NOME_PD, 50, 1, repeticao=rep), "importancia": otimo, "otimo": otimo})
        por_n, por_cap = tg.tabela_qualidade(linhas)
        perfil, n, quantidade, media, desvio, maximo, otimo_pct = por_n.linhas[0]
        self.assertEqual((perfil, n, quantidade), ("uniforme", 50, 4))
        self.assertAlmostEqual(media, 12.5)       # (40 + 0 + 10 + 0) / 4
        self.assertAlmostEqual(maximo, 40.0)
        self.assertAlmostEqual(otimo_pct, 50.0)   # 2 de 4 instâncias ótimas
        self.assertEqual(por_cap.linhas[0][1], "50%")


class TestProgramaPrincipal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.pasta = Path(cls._tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            exp.principal(["--rapido", "--saida", str(cls.pasta)])

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_gera_tabelas_a_partir_do_plano_reduzido(self):
        codigo, texto = executar("--entrada", str(self.pasta), "--sem-graficos")
        self.assertEqual(codigo, 0)
        tabelas = self.pasta / "tabelas"
        nomes = sorted(p.name for p in tabelas.iterdir())
        self.assertEqual(nomes, [
            "tabela1_crescimento_n.csv", "tabela2a_pd_varia_n.csv", "tabela2b_pd_varia_c.csv",
            "tabela3_guloso_escala.csv", "tabela4_qualidade_guloso.csv",
            "tabela4b_qualidade_por_capacidade.csv", "tabelas.md",
        ])
        self.assertFalse((self.pasta / "graficos").exists())
        md = (tabelas / "tabelas.md").read_text(encoding="utf-8")
        self.assertIn("### Experimento 1", md)
        self.assertEqual(md.count("### "), 6)  # uma seção por tabela
        # CSV: ponto decimal e uma linha por n.
        with open(tabelas / "tabela1_crescimento_n.csv", encoding="utf-8") as f:
            linhas = list(csv.reader(f))
        self.assertEqual([l[0] for l in linhas[1:]], ["6", "8", "10"])
        self.assertNotIn(",", linhas[1][1])

    def test_experimento_ausente_e_ignorado(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            gravar(pasta, exp.ARQUIVOS_SAIDA["exp3"], [linha("3", tg.NOME_GULOSO, 100, 1.0),
                                                       linha("3", tg.NOME_GULOSO, 200, 2.0)])
            codigo, texto = executar("--entrada", str(pasta), "--sem-graficos")
            self.assertEqual(codigo, 0)
            self.assertIn("será ignorado", texto)
            self.assertEqual(sorted(p.name for p in (pasta / "tabelas").iterdir()),
                             ["tabela3_guloso_escala.csv", "tabelas.md"])

    def test_sem_nenhum_csv_falha_com_mensagem(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, texto = executar("--entrada", tmp)
            self.assertEqual(codigo, 1)
            self.assertIn("Nenhum CSV", texto)

    def test_saida_separada_da_entrada(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, _ = executar("--entrada", str(self.pasta), "--saida", tmp, "--sem-graficos")
            self.assertEqual(codigo, 0)
            self.assertTrue((Path(tmp) / "tabelas" / "tabelas.md").exists())

    @unittest.skipUnless(TEM_MATPLOTLIB, "matplotlib não instalado")
    def test_gera_os_quatro_graficos(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, _ = executar("--entrada", str(self.pasta), "--saida", tmp)
            self.assertEqual(codigo, 0)
            graficos = Path(tmp) / "graficos"
            self.assertEqual(sorted(p.name for p in graficos.iterdir()),
                             sorted(nome for _, nome, _ in tg.GRAFICOS))
            for p in graficos.iterdir():
                self.assertEqual(p.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")  # PNG válido
                self.assertGreater(p.stat().st_size, 5_000)


if __name__ == "__main__":
    unittest.main()
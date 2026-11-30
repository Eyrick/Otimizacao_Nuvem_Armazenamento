"""Gera tabelas e gráficos a partir dos CSVs dos experimentos.

Uso, a partir da raiz do projeto (depois de executar_experimentos.py):

    python experiments/gerar_tabelas_graficos.py
    python experiments/gerar_tabelas_graficos.py --entrada outra/pasta
    python experiments/gerar_tabelas_graficos.py --sem-graficos

Lê os CSVs de experiments/resultados/ e grava, na mesma pasta:
    tabelas/tabelas.md      todas as tabelas, com vírgula decimal, para o relatório
    tabelas/<nome>.csv      cada tabela em CSV, com ponto decimal
    graficos/<nome>.png     um gráfico por experimento

As tabelas usam só a biblioteca padrão. Os gráficos exigem o matplotlib
(pip install matplotlib); sem ele, o script gera as tabelas e avisa.

Cada valor é a média das instâncias do experimento (cada uma já com a
mediana de suas medições). As colunas de razão comparam cada linha com a
anterior e trazem ao lado o valor que a teoria prevê.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from src.forca_bruta import NOME as NOME_FB  # noqa: E402
from src.guloso import NOME as NOME_GULOSO  # noqa: E402
from src.programacao_dinamica import NOME as NOME_PD  # noqa: E402

ENTRADA_PADRAO = RAIZ / "experiments" / "resultados"
ARQUIVOS = {
    "exp1": "exp1_crescimento_n.csv",
    "exp2": "exp2_pd_n_e_c.csv",
    "exp3": "exp3_guloso_escala.csv",
    "exp4": "exp4_qualidade_guloso.csv",
}
ALGORITMOS = (NOME_FB, NOME_PD, NOME_GULOSO)

# Cores validadas (paleta categórica, fundo branco). Cada algoritmo tem sua
# cor e seu marcador em todos os gráficos; os perfis usam outras três cores.
COR_ALGORITMO = {NOME_FB: "#257de0", NOME_PD: "#f47230", NOME_GULOSO: "#00b894"}
MARCADOR_ALGORITMO = {NOME_FB: "o", NOME_PD: "s", NOME_GULOSO: "^"}
COR_PERFIL = {"uniforme": "#6a4ce2", "realista": "#ee7fac", "correlacionado": "#008a17"}
MARCADOR_PERFIL = {"uniforme": "o", "realista": "s", "correlacionado": "^"}
TEXTO = "#191919"
TEXTO_SECUNDARIO = "#666666"
GRADE = "#e3e3e3"
EIXO = "#bdbdbd"
REFERENCIA = "#8a8a8a"


# ---------------------------------------------------------------------------
# Leitura e agregação
# ---------------------------------------------------------------------------

def ler(caminho: Path) -> list[dict]:
    """Lê um CSV de experimento, convertendo as colunas numéricas."""
    linhas = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            linhas.append({
                **l,
                "n": int(l["n"]),
                "fracao": float(l["fracao"]),
                "capacidade": int(l["capacidade"]),
                "repeticao": int(l["repeticao"]),
                "importancia": int(l["importancia"]),
                "otimo": int(l["otimo"]) if l["otimo"] else None,
                "tempo_s": float(l["tempo_s"]),
            })
    return linhas


def media_tempo_ms(linhas, filtro, chave) -> dict:
    """Média do tempo (ms) agrupada por `chave(linha)`, para as linhas de `filtro`."""
    grupos: dict = {}
    for l in linhas:
        if filtro(l):
            grupos.setdefault(chave(l), []).append(l["tempo_s"] * 1000)
    return {k: statistics.mean(v) for k, v in sorted(grupos.items())}


def perdas_percentuais(linhas) -> list[dict]:
    """Perda do Guloso em relação ao ótimo (%), com perfil, n e fração."""
    saida = []
    for l in linhas:
        if l["algoritmo"] == NOME_GULOSO and l["otimo"]:
            perda = (l["otimo"] - l["importancia"]) / l["otimo"] * 100
            saida.append({"perfil": l["perfil"], "n": l["n"], "fracao": l["fracao"], "perda": perda})
    return saida


def _razoes(valores: dict) -> list:
    """Razão de cada valor para o anterior (None na primeira linha)."""
    chaves = list(valores)
    return [None] + [valores[b] / valores[a] for a, b in zip(chaves, chaves[1:])]


def _esperadas(chaves, funcao) -> list:
    """Razão prevista pela teoria entre cada chave e a anterior."""
    return [None] + [funcao(b) / funcao(a) for a, b in zip(chaves, chaves[1:])]


# ---------------------------------------------------------------------------
# Tabelas
# ---------------------------------------------------------------------------

@dataclass
class Tabela:
    nome: str
    titulo: str
    cabecalho: list[str]
    linhas: list[list]
    casas: list[int | None]  # casas decimais por coluna (None: inteiro ou texto)
    nota: str = ""
    extras: dict = field(default_factory=dict)


def formatar(valor, casas, pt: bool) -> str:
    """Formata um valor de célula. pt=True usa vírgula decimal e ponto de milhar."""
    if valor is None:
        return "-" if pt else ""
    if casas is None:
        if isinstance(valor, int) and not isinstance(valor, bool) and pt:
            return f"{valor:,}".replace(",", ".")
        return str(valor)
    texto = f"{valor:.{casas}f}"
    if pt:
        inteiro, _, fracao = texto.partition(".")
        sinal = "-" if inteiro.startswith("-") else ""
        inteiro = f"{int(inteiro.lstrip('-')):,}".replace(",", ".")
        texto = sinal + inteiro + ("," + fracao if fracao else "")
    return texto


def tabela_crescimento_n(linhas) -> Tabela:
    por_alg = {a: media_tempo_ms(linhas, lambda l, a=a: l["algoritmo"] == a, lambda l: l["n"])
               for a in ALGORITMOS}
    ns = list(por_alg[NOME_FB])
    razao = _razoes(por_alg[NOME_FB])
    esperada = _esperadas(ns, lambda n: 2.0 ** n)
    quantidade = sum(1 for l in linhas if l["algoritmo"] == NOME_FB and l["n"] == ns[0])
    corpo = [
        [n, por_alg[NOME_FB][n], por_alg[NOME_PD][n], por_alg[NOME_GULOSO][n], razao[i], esperada[i]]
        for i, n in enumerate(ns)
    ]
    return Tabela(
        "tabela1_crescimento_n",
        "Experimento 1: tempo médio em função de n",
        ["n", "Força Bruta (ms)", "Prog. Dinâmica (ms)", "Guloso (ms)",
         "Razão da Força Bruta", "Razão esperada"],
        corpo, [None, 3, 3, 3, 2, 2],
        f"Média de {quantidade} instâncias por n. A razão compara a Força Bruta com a "
        "linha anterior; a esperada é 2^(variação de n).",
    )


def _tabela_pd(nome, titulo, eixo, rotulo_eixo, linhas, filtro, chave_eixo, n_de, c_de, nota):
    pd = media_tempo_ms(linhas, lambda l: filtro(l) and l["algoritmo"] == NOME_PD, chave_eixo)
    gu = media_tempo_ms(linhas, lambda l: filtro(l) and l["algoritmo"] == NOME_GULOSO, chave_eixo)
    chaves = list(pd)
    razao = _razoes(pd)
    esperada = _esperadas(chaves, lambda x: float(x))
    corpo = []
    for i, k in enumerate(chaves):
        celulas = n_de(k) * c_de(k)
        corpo.append([k, celulas, pd[k], pd[k] * 1e6 / celulas, razao[i], esperada[i], gu[k]])
    return Tabela(
        nome, titulo,
        [rotulo_eixo, "n · C", "Prog. Dinâmica (ms)", "ns por unidade de n · C",
         "Razão da PD", "Razão esperada", "Guloso (ms)"],
        corpo, [None, None, 3, 1, 2, 2, 3], nota,
    )


def tabela_pd_varia_n(linhas, capacidade_fixa) -> Tabela:
    return _tabela_pd(
        "tabela2a_pd_varia_n", f"Experimento 2a: Programação Dinâmica com C fixo ({capacidade_fixa} MB)",
        "n", "n", linhas, lambda l: l["experimento"] == "2a_varia_n", lambda l: l["n"],
        lambda n: n, lambda n: capacidade_fixa,
        "Se o tempo é proporcional a n · C, a coluna 'ns por unidade de n · C' fica "
        "aproximadamente constante e a razão acompanha a esperada.",
    )


def tabela_pd_varia_c(linhas, n_fixo) -> Tabela:
    return _tabela_pd(
        "tabela2b_pd_varia_c", f"Experimento 2b: Programação Dinâmica com n fixo ({n_fixo} arquivos)",
        "C", "C (MB)", linhas, lambda l: l["experimento"] == "2b_varia_c", lambda l: l["capacidade"],
        lambda c: n_fixo, lambda c: c,
        "O Guloso não depende de C: seu tempo fica estável enquanto o da PD cresce com C.",
    )


def tabela_guloso_escala(linhas) -> Tabela:
    g = media_tempo_ms(linhas, lambda l: True, lambda l: l["n"])
    ns = list(g)
    razao = _razoes(g)
    esperada = _esperadas(ns, lambda n: n * math.log2(n))
    corpo = [[n, g[n], g[n] * 1e6 / (n * math.log2(n)), razao[i], esperada[i]] for i, n in enumerate(ns)]
    return Tabela(
        "tabela3_guloso_escala", "Experimento 3: tempo do Guloso até 100.000 arquivos",
        ["n", "Guloso (ms)", "ns por unidade de n log₂ n", "Razão", "Razão esperada"],
        corpo, [None, 3, 1, 2, 2],
        "Nessas instâncias a Programação Dinâmica já exigiria tabelas com bilhões de posições.",
    )


def tabela_qualidade(linhas) -> tuple[Tabela, Tabela]:
    perdas = perdas_percentuais(linhas)
    grupos: dict = {}
    for p in perdas:
        grupos.setdefault((p["perfil"], p["n"]), []).append(p["perda"])
    corpo = []
    for (perfil, n), v in sorted(grupos.items()):
        corpo.append([perfil, n, len(v), statistics.mean(v),
                      statistics.stdev(v) if len(v) > 1 else 0.0, max(v),
                      100 * sum(1 for x in v if x == 0) / len(v)])
    por_n = Tabela(
        "tabela4_qualidade_guloso", "Experimento 4: perda do Guloso em relação ao ótimo",
        ["Perfil", "n", "Instâncias", "Perda média (%)", "Desvio (%)", "Perda máxima (%)",
         "Ótimo atingido (%)"],
        corpo, [None, None, None, 3, 3, 3, 1],
        "Perda = (ótimo − Guloso) / ótimo. A última coluna é a porcentagem de instâncias em "
        "que o Guloso atingiu o ótimo.",
    )
    por_fracao: dict = {}
    for p in perdas:
        por_fracao.setdefault((p["perfil"], p["fracao"]), []).append(p["perda"])
    corpo2 = [[perfil, f"{fracao:.0%}", len(v), statistics.mean(v), max(v)]
              for (perfil, fracao), v in sorted(por_fracao.items())]
    por_cap = Tabela(
        "tabela4b_qualidade_por_capacidade", "Experimento 4: perda do Guloso por capacidade",
        ["Perfil", "Capacidade (% do total)", "Instâncias", "Perda média (%)", "Perda máxima (%)"],
        corpo2, [None, None, None, 3, 3],
        "Média sobre todos os valores de n do experimento.",
    )
    return por_n, por_cap


def gravar_tabelas(tabelas: list[Tabela], pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    partes = []
    for t in tabelas:
        with open(pasta / f"{t.nome}.csv", "w", newline="", encoding="utf-8") as f:
            escritor = csv.writer(f)
            escritor.writerow(t.cabecalho)
            for linha in t.linhas:
                escritor.writerow([formatar(v, c, False) for v, c in zip(linha, t.casas)])
        md = [f"### {t.titulo}", "", "| " + " | ".join(t.cabecalho) + " |",
              "|" + "|".join("---" for _ in t.cabecalho) + "|"]
        for linha in t.linhas:
            md.append("| " + " | ".join(formatar(v, c, True) for v, c in zip(linha, t.casas)) + " |")
        if t.nota:
            md += ["", f"*{t.nota}*"]
        partes.append("\n".join(md))
    (pasta / "tabelas.md").write_text("\n\n".join(partes) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------

def _pt(valor: float, casas: int = 0) -> str:
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _preparar(plt):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "text.color": TEXTO, "axes.labelcolor": TEXTO_SECUNDARIO,
        "xtick.color": TEXTO_SECUNDARIO, "ytick.color": TEXTO_SECUNDARIO,
        "axes.edgecolor": EIXO, "axes.facecolor": "white", "figure.facecolor": "white",
        "savefig.facecolor": "white",
    })


def _estilo(ax, formatador_y=None, formatador_x=None):
    from matplotlib.ticker import FuncFormatter

    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(EIXO)
        ax.spines[lado].set_linewidth(1)
    ax.grid(axis="y", color=GRADE, linewidth=1, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    if formatador_y:
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: formatador_y(v)))
    if formatador_x:
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: formatador_x(v)))


def _linha(ax, xs, ys, cor, marcador, rotulo, **extra):
    ax.plot(xs, ys, color=cor, linewidth=2, marker=marcador, markersize=8,
            markeredgecolor="white", markeredgewidth=1.5, solid_capstyle="round",
            label=rotulo, zorder=3, **extra)


def _referencia(ax, xs, ys, rotulo):
    ax.plot(xs, ys, color=REFERENCIA, linewidth=1.5, linestyle=(0, (4, 3)), label=rotulo, zorder=2)


def _legenda(ax, **kw):
    leg = ax.legend(frameon=False, fontsize=10, labelcolor=TEXTO, **kw)
    return leg


def _fracoes_texto(linhas) -> str:
    """'30%, 50% e 70%' a partir das frações presentes nos dados."""
    itens = [f"{f:.0%}" for f in sorted({l["fracao"] for l in linhas})]
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def _titulo(fig, titulo, subtitulo):
    fig.text(0.01, 0.98, titulo, ha="left", va="top", fontsize=14, fontweight="bold", color=TEXTO)
    fig.text(0.01, 0.915, subtitulo, ha="left", va="top", fontsize=10.5, color=TEXTO_SECUNDARIO)


def _salvar(fig, caminho: Path):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(caminho, dpi=200)


def grafico_crescimento_n(plt, linhas, caminho):
    por_alg = {a: media_tempo_ms(linhas, lambda l, a=a: l["algoritmo"] == a, lambda l: l["n"])
               for a in ALGORITMOS}
    ns = list(por_alg[NOME_FB])
    fig, ax = plt.subplots(figsize=(8, 4.8))
    fig.subplots_adjust(top=0.80, left=0.11, right=0.80, bottom=0.14)
    base = por_alg[NOME_FB][ns[0]]
    _referencia(ax, ns, [base * 2.0 ** (n - ns[0]) for n in ns], "2ⁿ (referência)")
    for a in ALGORITMOS:
        _linha(ax, ns, [por_alg[a][n] for n in ns], COR_ALGORITMO[a], MARCADOR_ALGORITMO[a], a)
        ax.annotate(a, (ns[-1], por_alg[a][ns[-1]]), xytext=(9, 0), textcoords="offset points",
                    va="center", fontsize=10, color=TEXTO)
    ax.set_yscale("log")
    ax.set_xticks(ns)
    ax.set_xlabel("Número de arquivos (n)")
    ax.set_ylabel("Tempo médio (ms, escala log)")
    _estilo(ax, formatador_y=lambda v: _pt(v, 0 if v >= 1 else (2 if v >= 0.01 else 3)))
    _legenda(ax, loc="upper left")
    _titulo(fig, "Tempo de execução em função de n",
            f"Média por execução, instâncias uniformes, capacidade de {_fracoes_texto(linhas)} do total")
    _salvar(fig, caminho)


def grafico_pd_n_e_c(plt, linhas, caminho):
    from matplotlib.ticker import MaxNLocator

    n_pd = media_tempo_ms(linhas, lambda l: l["experimento"] == "2a_varia_n" and l["algoritmo"] == NOME_PD,
                          lambda l: l["n"])
    c_pd = media_tempo_ms(linhas, lambda l: l["experimento"] == "2b_varia_c" and l["algoritmo"] == NOME_PD,
                          lambda l: l["capacidade"])
    capacidade_fixa = next(l["capacidade"] for l in linhas if l["experimento"] == "2a_varia_n")
    n_fixo = next(l["n"] for l in linhas if l["experimento"] == "2b_varia_c")
    fig, eixos = plt.subplots(1, 2, figsize=(11, 4.8))
    fig.subplots_adjust(top=0.78, left=0.075, right=0.985, bottom=0.14, wspace=0.22)
    for ax, dados, titulo, rotulo_x in (
        (eixos[0], n_pd, f"C fixo em {_pt(capacidade_fixa)} MB", "Número de arquivos (n)"),
        (eixos[1], c_pd, f"n fixo em {_pt(n_fixo)} arquivos", "Capacidade C (MB)"),
    ):
        xs = list(dados)
        ys = [dados[x] for x in xs]
        k = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)  # ajuste y = k x
        _referencia(ax, [0, xs[-1]], [0, k * xs[-1]], "proporcional (ajuste)")
        _linha(ax, xs, ys, COR_ALGORITMO[NOME_PD], MARCADOR_ALGORITMO[NOME_PD], NOME_PD)
        ax.annotate(f"{_pt(ys[-1], 0)} ms", (xs[-1], ys[-1]), xytext=(-8, 10),
                    textcoords="offset points", ha="right", fontsize=10, color=TEXTO)
        ax.set_xlim(0, xs[-1] * 1.04)
        ax.set_ylim(bottom=0)
        ax.set_xlabel(rotulo_x)
        ax.set_title(titulo, loc="left", fontsize=11, color=TEXTO)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        _estilo(ax, formatador_y=lambda v: _pt(v, 0), formatador_x=lambda v: _pt(v))
        _legenda(ax, loc="upper left")
    eixos[0].set_ylabel("Tempo médio (ms)")
    repeticoes = max(l["repeticao"] for l in linhas) + 1
    _titulo(fig, "Tempo da Programação Dinâmica em função de n e de C",
            f"Média de {repeticoes} instâncias por ponto; a linha tracejada é a proporcionalidade ajustada aos dados")
    _salvar(fig, caminho)


def grafico_guloso_escala(plt, linhas, caminho):
    g = media_tempo_ms(linhas, lambda l: True, lambda l: l["n"])
    ns = list(g)
    ys = [g[n] for n in ns]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    fig.subplots_adjust(top=0.80, left=0.11, right=0.96, bottom=0.14)
    ref0 = ys[0] / (ns[0] * math.log2(ns[0]))
    _referencia(ax, ns, [ref0 * n * math.log2(n) for n in ns], "n log n (referência)")
    _linha(ax, ns, ys, COR_ALGORITMO[NOME_GULOSO], MARCADOR_ALGORITMO[NOME_GULOSO], NOME_GULOSO)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(ns)
    ax.set_xlabel("Número de arquivos (n, escala log)")
    ax.set_ylabel("Tempo médio (ms, escala log)")
    _estilo(ax, formatador_y=lambda v: _pt(v, 0 if v >= 1 else 1 if v >= 0.1 else 2),
            formatador_x=lambda v: _pt(v))
    ax.minorticks_off()
    _legenda(ax, loc="upper left")
    _titulo(fig, f"Guloso: {_pt(ys[-1], 0)} ms com {_pt(ns[-1])} arquivos",
            f"Tempo médio por execução, capacidade de {_fracoes_texto(linhas)} do total; "
            "a PD já exigiria tabelas com bilhões de posições")
    _salvar(fig, caminho)


def grafico_qualidade(plt, linhas, caminho):
    perdas = perdas_percentuais(linhas)
    perfis = [p for p in COR_PERFIL if any(x["perfil"] == p for x in perdas)]
    ns = sorted({p["n"] for p in perdas})
    fig, ax = plt.subplots(figsize=(8, 4.8))
    fig.subplots_adjust(top=0.80, left=0.11, right=0.96, bottom=0.14)
    for perfil in perfis:
        medias, maximos = [], []
        for n in ns:
            v = [p["perda"] for p in perdas if p["perfil"] == perfil and p["n"] == n]
            medias.append(statistics.mean(v))
            maximos.append(max(v))
        ax.errorbar(ns, medias, yerr=[[0] * len(ns), [m - a for m, a in zip(maximos, medias)]],
                    color=COR_PERFIL[perfil], linestyle="none", elinewidth=1, capsize=3, zorder=2)
        _linha(ax, ns, medias, COR_PERFIL[perfil], MARCADOR_PERFIL[perfil], perfil)
    ax.set_xscale("log")
    ax.set_xticks(ns)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Número de arquivos (n, escala log)")
    ax.set_ylabel("Perda em relação ao ótimo (%)")
    _estilo(ax, formatador_y=lambda v: _pt(v, 1), formatador_x=lambda v: _pt(v))
    ax.minorticks_off()
    _legenda(ax, loc="upper right", title="Perfil de instância", title_fontsize=10)
    _titulo(fig, "Perda do Guloso em relação ao ótimo, por perfil e tamanho",
            f"Ponto: média das instâncias; haste: pior caso observado (capacidades de {_fracoes_texto(linhas)})")
    _salvar(fig, caminho)


GRAFICOS = (
    ("exp1", "fig1_crescimento_n.png", grafico_crescimento_n),
    ("exp2", "fig2_pd_n_e_c.png", grafico_pd_n_e_c),
    ("exp3", "fig3_guloso_escala.png", grafico_guloso_escala),
    ("exp4", "fig4_qualidade_guloso.png", grafico_qualidade),
)


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------

def principal(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Gera tabelas e gráficos a partir dos CSVs dos experimentos.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--entrada", default=str(ENTRADA_PADRAO), help="pasta com os CSVs dos experimentos")
    p.add_argument("--saida", default=None, help="onde gravar tabelas/ e graficos/ (padrão: a entrada)")
    p.add_argument("--sem-graficos", action="store_true", help="gera só as tabelas")
    args = p.parse_args(argv)

    entrada = Path(args.entrada)
    saida = Path(args.saida) if args.saida else entrada
    dados = {}
    for chave, nome in ARQUIVOS.items():
        if (entrada / nome).exists():
            dados[chave] = ler(entrada / nome)
        else:
            print(f"Sem {nome}: o {chave} será ignorado (rode executar_experimentos.py).")
    if not dados:
        print(f"Nenhum CSV de experimento encontrado em {entrada}.")
        return 1

    tabelas = []
    if "exp1" in dados:
        tabelas.append(tabela_crescimento_n(dados["exp1"]))
    if "exp2" in dados:
        capacidade_fixa = next(l["capacidade"] for l in dados["exp2"] if l["experimento"] == "2a_varia_n")
        n_fixo = next(l["n"] for l in dados["exp2"] if l["experimento"] == "2b_varia_c")
        tabelas.append(tabela_pd_varia_n(dados["exp2"], capacidade_fixa))
        tabelas.append(tabela_pd_varia_c(dados["exp2"], n_fixo))
    if "exp3" in dados:
        tabelas.append(tabela_guloso_escala(dados["exp3"]))
    if "exp4" in dados:
        tabelas.extend(tabela_qualidade(dados["exp4"]))
    gravar_tabelas(tabelas, saida / "tabelas")
    print(f"{len(tabelas)} tabelas em {saida / 'tabelas'} (tabelas.md e um CSV por tabela).")

    if args.sem_graficos:
        return 0
    try:
        import matplotlib

        matplotlib.use("Agg")  # grava arquivos, sem abrir janela
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib não está instalado: gráficos não gerados (pip install matplotlib).")
        return 0
    _preparar(plt)
    for chave, nome, funcao in GRAFICOS:
        if chave in dados:
            funcao(plt, dados[chave], saida / "graficos" / nome)
            plt.close("all")
            print(f"Gráfico {saida / 'graficos' / nome}")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
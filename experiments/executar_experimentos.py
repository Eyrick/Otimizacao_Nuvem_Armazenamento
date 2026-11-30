"""Experimentos computacionais: mede tempo e qualidade dos três algoritmos.

Uso, a partir da raiz do projeto:

    python experiments/executar_experimentos.py            # plano completo
    python experiments/executar_experimentos.py --rapido   # versão reduzida
    python experiments/executar_experimentos.py --exp 1 4  # só alguns

Experimentos (cada um confronta uma previsão da seção 5.5 do relatório):
    1. Crescimento em n: Força Bruta, Programação Dinâmica e Guloso em
       instâncias pequenas (n de 10 a 22). Espera-se que o tempo da Força
       Bruta dobre a cada arquivo acrescentado.
    2. Programação Dinâmica com n e C isolados: primeiro n varia com C fixo,
       depois C varia com n fixo. Espera-se tempo proporcional a n · C.
    3. Escala do Guloso: de 1.000 a 100.000 arquivos, onde a PD já é inviável.
    4. Qualidade do Guloso: perda em relação ao ótimo (dado pela PD) em três
       perfis de instância e três capacidades.

Cada execução de um algoritmo é medida `--medicoes` vezes (padrão 3) e a
mediana é registrada. Em cada instância o programa confere que a Força Bruta
e a PD chegam ao mesmo valor e que o Guloso nunca o supera; se isso falhar,
o experimento é interrompido em vez de gravar dados errados.

Saída (por padrão em experiments/resultados/), um CSV por experimento:
    exp1_crescimento_n.csv, exp2_pd_n_e_c.csv, exp3_guloso_escala.csv,
    exp4_qualidade_guloso.csv, e ambiente.txt (máquina e parâmetros usados).

Os arquivos de cada instância vêm de um gerador com semente fixa
(scripts/gerar_exemplos.py), então os experimentos são reproduzíveis.
Os tempos, claro, dependem da máquina.
"""

from __future__ import annotations

import argparse
import csv
import gc
import os
import platform
import statistics
import sys
import time
from datetime import date
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

from gerar_exemplos import PERFIS, gerar  # noqa: E402
from src.forca_bruta import NOME as NOME_FB, forca_bruta  # noqa: E402
from src.gerador import SEMENTE_PADRAO  # noqa: E402
from src.guloso import NOME as NOME_GULOSO, guloso  # noqa: E402
from src.leitura import montar_instancia  # noqa: E402
from src.modelo import Instancia  # noqa: E402
from src.programacao_dinamica import NOME as NOME_PD, programacao_dinamica  # noqa: E402

MEDICOES_PADRAO = 3

CAMPOS = (
    "experimento", "algoritmo", "perfil", "n", "fracao", "capacidade",
    "repeticao", "semente", "importancia", "otimo", "espaco_usado",
    "tempo_s", "tempo_min_s",
)

TODOS = ((NOME_FB, forca_bruta), (NOME_PD, programacao_dinamica), (NOME_GULOSO, guloso))
PD_E_GULOSO = TODOS[1:]
SO_GULOSO = TODOS[2:]

# Parâmetros de cada experimento. Edite aqui para mudar o plano.
PLANO_COMPLETO = {
    "exp1": {"ns": (10, 12, 14, 16, 18, 20, 22), "fracoes": (0.3, 0.5, 0.7), "repeticoes": 5},
    "exp2": {
        "ns": (100, 200, 400, 800, 1600, 3200), "capacidade_fixa": 2000,
        "n_fixo": 800, "capacidades": (500, 1000, 2000, 4000, 8000, 16000),
        "repeticoes": 5,
    },
    "exp3": {"ns": (1000, 5000, 10000, 50000, 100000), "fracao": 0.3, "repeticoes": 5},
    "exp4": {
        "perfis": PERFIS, "ns": (50, 100, 200, 400),
        "fracoes": (0.3, 0.5, 0.7), "repeticoes": 10,
    },
}
PLANO_RAPIDO = {
    "exp1": {"ns": (6, 8, 10), "fracoes": (0.3, 0.7), "repeticoes": 2},
    "exp2": {
        "ns": (50, 100), "capacidade_fixa": 300,
        "n_fixo": 50, "capacidades": (100, 200), "repeticoes": 2,
    },
    "exp3": {"ns": (100, 500), "fracao": 0.3, "repeticoes": 2},
    "exp4": {"perfis": PERFIS, "ns": (20, 40), "fracoes": (0.3, 0.7), "repeticoes": 2},
}

ARQUIVOS_SAIDA = {
    "exp1": "exp1_crescimento_n.csv",
    "exp2": "exp2_pd_n_e_c.csv",
    "exp3": "exp3_guloso_escala.csv",
    "exp4": "exp4_qualidade_guloso.csv",
}


class ErroExperimento(RuntimeError):
    """Resultado inconsistente entre algoritmos (indica defeito, não ruído)."""


def medir(funcao: Callable[[Instancia], object], instancia: Instancia, medicoes: int):
    """Executa `funcao` várias vezes; devolve (último resultado, lista de tempos)."""
    resultado = None
    tempos = []
    for _ in range(medicoes):
        gc.collect()  # coleta antes de medir para reduzir ruído
        resultado = funcao(instancia)
        tempos.append(resultado.tempo)
    return resultado, tempos


def _rodar(experimento, perfil, instancia, fracao, repeticao, semente, algoritmos, medicoes):
    """Roda os algoritmos numa instância, confere os resultados e devolve as linhas."""
    medidos = {nome: medir(funcao, instancia, medicoes) for nome, funcao in algoritmos}
    contexto = (
        f"{experimento}, perfil={perfil}, n={instancia.n}, C={instancia.capacidade}, "
        f"semente={semente}"
    )

    valor = {nome: r.importancia_total for nome, (r, _) in medidos.items()}
    exatos = {valor[nome] for nome in (NOME_FB, NOME_PD) if nome in valor}
    if len(exatos) > 1:
        raise ErroExperimento(f"Força Bruta e PD discordam ({contexto}): {valor}")
    otimo = exatos.pop() if exatos else None
    if otimo is not None and NOME_GULOSO in valor and valor[NOME_GULOSO] > otimo:
        raise ErroExperimento(f"O Guloso superou o ótimo ({contexto}): {valor}")

    linhas = []
    for nome, (r, tempos) in medidos.items():
        linhas.append({
            "experimento": experimento,
            "algoritmo": nome,
            "perfil": perfil,
            "n": instancia.n,
            "fracao": fracao,
            "capacidade": instancia.capacidade,
            "repeticao": repeticao,
            "semente": semente,
            "importancia": r.importancia_total,
            "otimo": "" if otimo is None else otimo,
            "espaco_usado": r.espaco_usado,
            "tempo_s": f"{statistics.median(tempos):.9f}",
            "tempo_min_s": f"{min(tempos):.9f}",
        })
    return linhas


def _arquivos(perfil: str, n: int, semente: int, repeticao: int):
    """Arquivos da repetição r. Devolve (arquivos, semente efetivamente usada)."""
    return gerar(perfil, n, semente + repeticao), semente + repeticao + 10_000 * n


# ---------------------------------------------------------------------------
# Experimentos
# ---------------------------------------------------------------------------

def exp1_crescimento_n(plano, medicoes, semente, avisar):
    linhas = []
    for n in plano["ns"]:
        for r in range(plano["repeticoes"]):
            arquivos, usada = _arquivos("uniforme", n, semente, r)
            for fracao in plano["fracoes"]:
                instancia = montar_instancia(arquivos, fracao=fracao)
                linhas += _rodar("1_crescimento_n", "uniforme", instancia, fracao, r, usada,
                                 TODOS, medicoes)
        avisar(f"  n = {n}")
    return linhas


def exp2_pd_n_e_c(plano, medicoes, semente, avisar):
    linhas = []

    def rodar(experimento, n, capacidade, r):
        arquivos, usada = _arquivos("uniforme", n, semente, r)
        instancia = montar_instancia(arquivos, capacidade=capacidade)
        fracao = round(capacidade / instancia.tamanho_total, 4)
        return _rodar(experimento, "uniforme", instancia, fracao, r, usada,
                      PD_E_GULOSO, medicoes)

    for n in plano["ns"]:
        for r in range(plano["repeticoes"]):
            linhas += rodar("2a_varia_n", n, plano["capacidade_fixa"], r)
        avisar(f"  n = {n}, C = {plano['capacidade_fixa']}")
    for capacidade in plano["capacidades"]:
        for r in range(plano["repeticoes"]):
            linhas += rodar("2b_varia_c", plano["n_fixo"], capacidade, r)
        avisar(f"  n = {plano['n_fixo']}, C = {capacidade}")
    return linhas


def exp3_guloso_escala(plano, medicoes, semente, avisar):
    linhas = []
    for n in plano["ns"]:
        for r in range(plano["repeticoes"]):
            arquivos, usada = _arquivos("uniforme", n, semente, r)
            instancia = montar_instancia(arquivos, fracao=plano["fracao"])
            linhas += _rodar("3_guloso_escala", "uniforme", instancia, plano["fracao"], r,
                             usada, SO_GULOSO, medicoes)
        avisar(f"  n = {n}")
    return linhas


def exp4_qualidade_guloso(plano, medicoes, semente, avisar):
    # O tempo não é o foco aqui; uma medição por algoritmo basta.
    linhas = []
    for perfil in plano["perfis"]:
        for n in plano["ns"]:
            for r in range(plano["repeticoes"]):
                arquivos, usada = _arquivos(perfil, n, semente, r)
                for fracao in plano["fracoes"]:
                    instancia = montar_instancia(arquivos, fracao=fracao)
                    linhas += _rodar("4_qualidade_guloso", perfil, instancia, fracao, r,
                                     usada, PD_E_GULOSO, 1)
            avisar(f"  {perfil}, n = {n}")
    return linhas


EXPERIMENTOS = {
    "exp1": ("Experimento 1: crescimento em n", exp1_crescimento_n),
    "exp2": ("Experimento 2: Programação Dinâmica, n e C isolados", exp2_pd_n_e_c),
    "exp3": ("Experimento 3: escala do Guloso", exp3_guloso_escala),
    "exp4": ("Experimento 4: qualidade do Guloso", exp4_qualidade_guloso),
}


# ---------------------------------------------------------------------------
# Saída
# ---------------------------------------------------------------------------

def gravar_csv(linhas, caminho: Path) -> None:
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(linhas)


def gravar_ambiente(caminho: Path, args, plano) -> None:
    linhas = [
        f"Data: {date.today().isoformat()}",
        f"Python: {platform.python_version()} ({platform.python_implementation()})",
        f"Sistema: {platform.platform()}",
        f"Processador: {platform.processor() or platform.machine()}",
        f"Núcleos: {os.cpu_count()}",
        f"Medições por execução: {args.medicoes} (mediana registrada)",
        f"Semente base: {args.semente}",
        f"Plano: {'reduzido (--rapido)' if args.rapido else 'completo'}",
    ]
    for chave in args.exp:
        linhas.append(f"{chave}: {plano[chave]}")
    caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")


def _tabela(titulo, cabecalho, linhas):
    textos = [[str(c) for c in linha] for linha in linhas]
    larguras = [max(len(str(c)) for c in col) for col in zip(cabecalho, *textos)]
    print(titulo)
    print("  " + "  ".join(str(c).rjust(w) for c, w in zip(cabecalho, larguras)))
    for linha in textos:
        print("  " + "  ".join(c.rjust(w) for c, w in zip(linha, larguras)))


def resumir(chave: str, linhas) -> None:
    """Mostra no terminal um resumo curto (as tabelas finais ficam para o relatório)."""
    if chave == "exp4":
        ganhos = {}
        for l in linhas:
            if l["algoritmo"] == NOME_GULOSO:
                perda = (l["otimo"] - l["importancia"]) / l["otimo"] * 100
                ganhos.setdefault((l["perfil"], l["n"]), []).append(perda)
        _tabela(
            "  Perda média do Guloso em relação ao ótimo (%):",
            ("perfil", "n", "perda média", "perda máxima"),
            [(p, n, f"{statistics.mean(v):.2f}", f"{max(v):.2f}") for (p, n), v in sorted(ganhos.items())],
        )
        return
    eixo = {"exp1": "n", "exp2": "n", "exp3": "n"}[chave]
    grupos = {}
    for l in linhas:
        chave_grupo = (l["experimento"], l[eixo] if l["experimento"] != "2b_varia_c" else l["capacidade"], l["algoritmo"])
        grupos.setdefault(chave_grupo, []).append(float(l["tempo_s"]))
    _tabela(
        "  Tempo médio por execução (s):",
        ("experimento", "n ou C", "algoritmo", "tempo"),
        [(e, x, a, f"{statistics.mean(v):.6f}") for (e, x, a), v in sorted(grupos.items())],
    )


def principal(argv: list[str] | None = None, plano_base=None) -> int:
    p = argparse.ArgumentParser(
        description="Executa os experimentos computacionais do projeto.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--saida", default=str(RAIZ / "experiments" / "resultados"),
                   help="pasta onde os CSVs são gravados")
    p.add_argument("--exp", nargs="+", choices=("1", "2", "3", "4"), default=["1", "2", "3", "4"],
                   help="quais experimentos executar")
    p.add_argument("--rapido", action="store_true", help="plano reduzido, para testar")
    p.add_argument("--medicoes", type=int, default=MEDICOES_PADRAO,
                   help="execuções de cada algoritmo por instância (mediana)")
    p.add_argument("--semente", type=int, default=SEMENTE_PADRAO)
    args = p.parse_args(argv)
    if args.medicoes < 1:
        p.error("--medicoes deve ser pelo menos 1.")
    args.exp = [f"exp{e}" for e in args.exp]

    plano = plano_base or (PLANO_RAPIDO if args.rapido else PLANO_COMPLETO)
    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    def avisar(texto):
        print(texto, flush=True)

    inicio = time.perf_counter()
    for chave in args.exp:
        titulo, funcao = EXPERIMENTOS[chave]
        print(titulo, flush=True)
        t0 = time.perf_counter()
        linhas = funcao(plano[chave], args.medicoes, args.semente, avisar)
        gravar_csv(linhas, saida / ARQUIVOS_SAIDA[chave])
        print(f"  {len(linhas)} linhas em {saida / ARQUIVOS_SAIDA[chave]} "
              f"({time.perf_counter() - t0:.1f} s)")
        resumir(chave, linhas)
    gravar_ambiente(saida / "ambiente.txt", args, plano)
    print(f"Concluído em {time.perf_counter() - inicio:.1f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
# /// script
# dependencies = ["marimo", "pysmt", "z3-solver"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    from fractions import Fraction
    import time
    from pysmt.shortcuts import (
        And,
        Equals,
        GE,
        GT,
        Implies,
        Int,
        LE,
        LT,
        Minus,
        Not,
        Or,
        Plus,
        Real,
        Solver,
        Symbol,
        TRUE,
        Times,
    )
    from pysmt.typing import INT, REAL


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Resumo do Exercício 1: Pâncreas artificial

    ## Contexto & Visão Geral
    Um **pâncreas artificial** é uma bomba de insulina controlada por um sensor contínuo de glicose
    num doente com diabetes tipo 1. O controlador tem de manter a glicemia num intervalo seguro:
    insulina a menos provoca **hiperglicemia** e insulina a mais provoca **hipoglicemia** (o risco
    mais grave a curto prazo).

    A dificuldade está no atraso da atuação: a insulina já injetada continua a baixar a glicose
    mesmo depois de a infusão parar. Por isso, em vez de olhar apenas para a glicose atual $G$,
    o controlador decide também com base na **glicose prevista**:

    $$G_p = G - \frac{a}{b}\,I$$

    que representa o valor para onde a glicose tende se a infusão parar.

    O sensor é lido de $\Delta$ em $\Delta$ minutos e o controlador escolhe a taxa de infusão $u$.
    As variáveis contínuas são a glicose $G$ (mg/dL), a insulina ativa $I$ (U) e o relógio do modo
    $t$ (min). Em cada passo é escolhida de forma **não determinista** uma entrada de glicose
    $r \in [0, r_{\max}]$ (refeições e produção hepática). Entre leituras, a dinâmica é aproximada
    por um passo de Euler:

    $$G' = G + \Delta\,(r - a\,I) \qquad I' = I + \Delta\,(u - b\,I) \qquad t' = t + \Delta$$

    O sistema é modelado como um **autómato híbrido** com quatro modos (`BASAL` com $u_b$, `BOLUS`
    com $u_B$, `SUSP` com $0$ e `ALARME` absorvente) e transições discretas **urgentes**.
    No estado inicial, o modo é `BASAL`, $t = 0$, $G \in [100, 180]$ e $I \in [0, 20]$, com os
    parâmetros de referência:

    | $\Delta$ | $a$ | $b$ | $u_b$ | $u_B$ | $r_{\max}$ | $L_s$ | $T_B$ | $T_S$ |
    |---|---|---|---|---|---|---|---|---|
    | 10 min | 0,02 mg/(dL·U·min) | 0,05 /min | 1 U/min | 3 U/min | 1,2 mg/dL/min | 90 mg/dL | 30 min | 30 min |

    ---

    ## Propriedades a verificar
    * **Segurança (hipoglicemia):** nunca ocorre hipoglicemia, isto é, $G \ge 70$ em todos os estados alcançáveis.
    * **Segurança (alarme):** o modo `ALARME` (atingido quando $G < 50 \lor G > 300$) é inalcançável.
    * **Vivacidade limitada:** após uma refeição (`BOLUS`, $G = 210$, $I = 0$, $t = 0$) e com $r \le 0{,}5$,
      determinar durante quanto tempo, no pior caso, a glicose permanece acima de $180$ mg/dL.
    * **Dependência paramétrica:** avaliar o efeito de reduzir $L_s$ para $72$ mg/dL e deduzir uma
      relação entre $L_s$, $\Delta$, $a$, $b$ e $u_B$ que garanta a segurança.

    ---

    ## Objetivos Principais
    1. **Alínea 1, o autómato híbrido:** desenhar os modos, invariantes, fluxos, guardas e *resets*.
    2. **Alínea 2, o FOTS (R1):** implementar `cria_modelo(P)` em `pySMT` com transições não
       temporizadas (mudança de modo) e temporizadas (um passo de Euler), garantindo urgência.
    3. **Alínea 3, BMC (R2):** implementar `bmc(modelo, prop, K)` e verificar que até $K = 20$
       transições valem $G \ge 70$ e `m != ALARME`.
    4. **Alínea 4, $k$-indução e invariante indutivo (R3):** implementar `k_inducao(modelo, prop, k)`
       e `e_invariante(modelo, inv)`; explicar porque a $k$-indução falha para $G \ge 70$ e provar
       as duas propriedades para qualquer número de passos com um invariante mais forte.
    5. **Alínea 5, vivacidade limitada (R4):** calcular, a partir do estado pós-refeição, o comprimento
       do traço mais longo com $G > 180$ em todos os estados e o número de transições temporizadas.
    6. **Alínea 6, contraexemplo com $L_s = 72$ (R5):** repetir a verificação com $L_s = 72$, apresentar
       e interpretar o contraexemplo e deduzir uma condição de segurança sobre os parâmetros.

    ---

    ## Decisões de interpretação
    * **Biblioteca e *solver*:** usa-se `pySMT` com o *solver* `Z3`, importando `Fraction`, `time` e as
      primitivas do `pySMT` uma única vez no bloco `app.setup`.
    * **Constantes exatas:** todos os parâmetros decimais são codificados como racionais exatos com
      `Real(Fraction("..."))` (por exemplo, `Real(Fraction("0.02"))`). Usar *floats* diretamente
      introduz a expansão binária inexata no Z3, degradando o desempenho do BMC e podendo fazer
      falhar provas indutivas por erros de arredondamento.
    * **Um FOTS parametrizado (`cria_modelo(P)`):** recebe um dicionário de parâmetros `P` e devolve
      o FOTS $\langle \mathsf{X}, \mathsf{I}, \mathsf{T} \rangle$, expondo a criação da $i$-ésima
      cópia das variáveis de estado $\mathsf{X}_i$, o predicado inicial $\mathsf{I}(\mathsf{X})$ e a
      relação de transição $\mathsf{T}(\mathsf{X}, \mathsf{X}')$. Alterar $L_s$ na alínea 6 (ou testar
      extensões bónus) exige apenas uma nova chamada a `cria_modelo`.
    * **Representação do estado:** os modos são codificados como inteiros (`BASAL = 0`, `BOLUS = 1`,
      `SUSP = 2`, `ALARME = 3`) com variável `m` do tipo `INT` (restringida a $\{0,1,2,3\}$ por
      `init`, `trans` e pelos invariantes). As variáveis contínuas $G$, $I$, $t$ e a entrada $r$
      têm tipo `REAL`.
    * **Entrada não determinista $r$:** integra cada cópia $\mathsf{X}_i$ e é restringida a
      $0 \le r \le r_{\max}$ nas transições temporizadas, permitindo um valor independente em cada passo.
    * **Urgência das transições discretas:** $\mathsf{T}$ é a disjunção entre as transições **não
      temporizadas** (alteram `m`, aplicam o *reset* $t' = 0$ quando previsto e preservam $G$ e $I$)
      e a transição **temporizada** (mantém `m`, aplica Euler e exige explicitamente que nenhuma
      guarda de saída do modo atual esteja ativa no estado de partida, incluindo a negação de
      $G < 50 \lor G > 300$).
    * **Guarda `BASAL → BOLUS` e `ALARME`:** segue-se a tabela completa do enunciado, onde
      `BASAL → BOLUS` exige $G > 180 \land G_p \ge L_s$. Quando a guarda de `ALARME`
      ($G < 50 \lor G > 300$) coincide com outra guarda ativa, a escolha é não determinista; uma vez
      no modo `ALARME` (absorvente), não existem transições discretas de saída e o sistema permanece
      nesse modo por *stuttering* (sem evolução no tempo).
    * **Estratégia de BMC:** verificação incremental com `push`/`pop` no Z3, testando $k = 0, 1, \dots, K$
      e devolvendo o primeiro $k$ com contraexemplo (junto com o traço legível), ou `None`.
    * **Vivacidade limitada:** tratada como procura do traço mais longo a partir do estado pós-refeição
      com $r \in [0, 0{,}5]$ e $G > 180$ em todos os estados, distinguindo o número total de transições
      do número de transições temporizadas (cada uma correspondente a $\Delta = 10$ min).

    ---

    ## Método
    1. Desenhar o autómato híbrido com modos, invariantes, fluxos, guardas e *resets*.
    2. Codificar o FOTS parametrizado em `pySMT` com constantes racionais exatas e urgência explícita.
    3. Verificar as duas propriedades de segurança até $K = 20$ por BMC incremental.
    4. Aplicar $k$-indução, analisar o contraexemplo de indução e construir um invariante indutivo a
       partir da evolução de $G_p$, validando-o com `e_invariante`.
    5. Determinar o pior tempo pós-refeição acima de $180$ mg/dL, repetir a verificação com $L_s = 72$
       e deduzir a desigualdade de segurança entre os parâmetros.

    ---

    ## Validação e Testes Automáticos
    1. **Validade dos traços do BMC:** todo o traço devolvido começa num estado inicial ($\mathsf{I}(\mathsf{X}_0)$)
       e cada par consecutivo de estados satisfaz $\mathsf{T}(\mathsf{X}_i, \mathsf{X}_{i+1})$.
    2. **Verificação da urgência:** em cada traço, nenhuma transição temporizada parte de um estado
       com uma guarda de saída ativa.
    3. **Invariante válido ($L_s = 90$):** o invariante da alínea 4 passa nas três condições de
       `e_invariante` ($\mathsf{I} \to \mathsf{inv}$, $\mathsf{inv} \land \mathsf{T} \to \mathsf{inv}'$
       e $\mathsf{inv} \to \mathsf{prop}$) para $G \ge 70$ e `m != ALARME`.
    4. **Falha com $L_s = 72$:** o mesmo invariante deixa de passar em `e_invariante` e o `bmc`
       devolve um contraexemplo válido que viola a segurança.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---
    # Alínea 1: O Autómato Híbrido

    ## Variáveis, fluxos e estado inicial
    O autómato híbrido $\mathcal{H} = (\mathsf{Modos}, \mathsf{X}, \mathsf{Init}, \mathsf{Inv}, \mathsf{Flow}, \mathsf{Trans})$ modela o pâncreas artificial com:

    * **Modos:** $\mathsf{Modos} = \{\mathsf{BASAL},\,\mathsf{BOLUS},\,\mathsf{SUSP},\,\mathsf{ALARME}\}$.
    * **Variáveis contínuas:** $\mathsf{X} = (G, I, t)$ — glicose (mg/dL), insulina ativa (U) e relógio do modo (min).
    * **Entrada não determinista:** $r \in [0, r_{\max}]$, escolhida a cada passo (com $r_{\max} = 1{,}2\text{ mg/dL/min}$).
    * **Glicose prevista (variável auxiliar):**
    $$G_p \equiv G - \frac{a}{b}\,I \qquad \left(\frac{a}{b} = \frac{0{,}02}{0{,}05} = 0{,}4\right)$$
    * **Fluxos contínuos** (para um modo com infusão $u$):
    $$\frac{dG}{dt} = r - a\,I, \qquad \frac{dI}{dt} = u - b\,I, \qquad \frac{dt}{dt} = 1$$
    Na codificação em FOTS (Alínea 2), a dinâmica entre leituras separadas por $\Delta = 10$ min é aproximada por um passo de Euler:
    $$G' = G + \Delta(r - a\,I), \qquad I' = I + \Delta(u - b\,I), \qquad t' = t + \Delta$$
    * **Estado inicial ($\mathsf{Init}$):** modo $\mathsf{BASAL}$ com $t = 0$, $G \in [100, 180]$ e $I \in [0, 20]$.

    ## Invariantes de modo (urgência)
    Como as transições discretas são **urgentes**, o tempo só pode avançar num modo $\ell$ enquanto **nenhuma** guarda de saída estiver ativa, isto é, $\mathsf{Inv}_\ell \equiv \bigwedge_{(\ell,\ell')} \neg g_{\ell,\ell'}$:

    * **`BASAL`:** $\neg(G_p < L_s) \land \neg(G > 180 \land G_p \ge L_s) \land \neg(G < 50 \lor G > 300) \;\equiv\; 50 \le G \le 180 \land G_p \ge L_s$.
    * **`BOLUS`:** $\neg(G_p < L_s) \land \neg(t \ge T_B \lor G \le 140) \land \neg(G < 50 \lor G > 300) \;\equiv\; 140 < G \le 300 \land G_p \ge L_s \land t < T_B$.
    * **`SUSP`:** $\neg(G > 100 \land t \ge T_S) \land \neg(G < 50 \lor G > 300) \;\equiv\; 50 \le G \le 300 \land (G \le 100 \lor t < T_S)$.
    * **`ALARME`:** não tem transições de saída $\implies \mathsf{Inv}_{\mathsf{ALARME}} \equiv \mathsf{True}$ (modo absorvente).

    ## Tabela completa do autómato

    | Modo | Infusão $u$ | Invariante $\mathsf{Inv}$ | Fluxo ($\dot{G},\,\dot{I},\,\dot{t}$) | Destino | Guarda | Reset |
    | :--- | :---: | :--- | :--- | :--- | :--- | :---: |
    | `BASAL` | $u_b = 1$ | $50 \le G \le 180 \land G_p \ge L_s$ | $(r - aI,\; u_b - bI,\; 1)$ | `SUSP`<br>`BOLUS`<br>`ALARME` | $G_p < L_s$<br>$G > 180 \land G_p \ge L_s$<br>$G < 50 \lor G > 300$ | $t := 0$<br>$t := 0$<br>— |
    | `BOLUS` | $u_B = 3$ | $140 < G \le 300 \land G_p \ge L_s \land t < T_B$ | $(r - aI,\; u_B - bI,\; 1)$ | `SUSP`<br>`BASAL`<br>`ALARME` | $G_p < L_s$<br>$t \ge T_B \lor G \le 140$<br>$G < 50 \lor G > 300$ | $t := 0$<br>—<br>— |
    | `SUSP` | $0$ | $50 \le G \le 300 \land (G \le 100 \lor t < T_S)$ | $(r - aI,\; -bI,\; 1)$ | `BASAL`<br>`ALARME` | $G > 100 \land t \ge T_S$<br>$G < 50 \lor G > 300$ | —<br>— |
    | `ALARME` | — | $\mathsf{True}$ | *(absorvente)* | — | — | — |
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Diagrama do autómato híbrido

    ```text
                                          Init: t = 0
                                 G in [100, 180], I in [0, 20]
                                               |
                                               v
                              +----------------------------------+
       +----------------------| BASAL                u = u_b = 1 |----------------------+
       |                      | Inv: 50<=G<=180 /\ G_p>=L_s      |                      |
       |              +------>| dG/dt = r - a*I                  |<------+              |
       |              |       | dI/dt = u_b - b*I,  dt/dt = 1    |       |              |
       |              |       +----------------------------------+       |              |
       | G_p < L_s    | G > 100 /\ t >= T_S    |    t >= T_B \/ G <= 140 | G > 180      |
       | t := 0       |                        | G < 50 \/ G > 300       | /\ G_p>=L_s  |
       |              |                        |                         | t := 0       |
       |              |                        v                         |              |
       |              |              +--------------------+              |              |
       |              |              |       ALARME       |              |              |
       |              |              |    (absorvente)    |              |              |
       |              |              |     Inv: True      |              |              |
       |              |              +--------------------+              |              |
       |              |                ^                ^                |              |
       |              |                | G<50 \/ G>300  |                |              |
       v              |                |    (ambos)     |                |              v
    +------------------------------+   |                |   +------------------------------+
    | SUSP                   u = 0 |---+                +---| BOLUS            u = u_B = 3 |
    | Inv: 50 <= G <= 300          |                        | Inv: 140 < G <= 300          |
    |   /\ (G <= 100 \/ t < T_S)   |       G_p < L_s        |   /\ G_p >= L_s /\ t < T_B   |
    | dG/dt = r - a*I              |<-----------------------| dG/dt = r - a*I              |
    | dI/dt = -b*I,  dt/dt = 1     |         t := 0         | dI/dt = u_B - b*I, dt/dt = 1 |
    +------------------------------+                        +------------------------------+
    ```

    *Notação:* `/\` conjunção ($\land$), `\/` disjunção ($\lor$). Todas as transições são
    **urgentes** e a entrada `r in [0, r_max]` é escolhida de forma não determinista em cada passo.
    Em `ALARME` não há transições de saída e a infusão `u` não é especificada.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Notas de modelação e subtilezas

    1. **Guarda `BASAL -> BOLUS`:** segue-se a especificação completa de `pancreas_artificial_enunciado.py`
       ($G > 180 \land G_p \ge L_s$, com *reset* $t := 0$), e não a versão resumida do `README.md` (que omite
       $G_p \ge L_s$ e os *resets*). Assim, `BASAL -> SUSP` e `BASAL -> BOLUS` são mutuamente exclusivas.
    2. **Guardas sobrepostas (não determinismo):**
       * Em `BOLUS`, a guarda para `SUSP` ($G_p < L_s$) pode ficar ativa em simultâneo com a guarda para `BASAL`
         ($t \ge T_B \lor G \le 140$). Caso escolha `BASAL`, a guarda `BASAL -> SUSP` permanece imediatamente ativa
         devido à urgência, pelo que `BOLUS -> BASAL -> SUSP` é equivalente em tempo zero (mesmos $G, I$ e $t := 0$).
       * A guarda de `ALARME` ($G < 50 \lor G > 300$) sobrepõe-se às restantes saídas de cada modo. Como `ALARME` é
         absorvente e urgente, manter a escolha não determinista ou dar-lhe prioridade conduz ao mesmo resultado de segurança.
    3. **Passagem de duração nula (`BOLUS -> BASAL -> BOLUS`):** quando $G > 180 \land G_p \ge L_s \land t \ge T_B$,
       o sistema pode sair de `BOLUS` para `BASAL` e regressar imediatamente a `BOLUS` com $t := 0$, acrescentando
       duas transições discretas sem avançar o relógio. Não forma um ciclo infinito de tempo zero (pois o *reset*
       $t := 0$ obriga o tempo a voltar a acumular $T_B$ antes de nova saída por tempo), mas motiva a distinção
       entre *comprimento total do traço* e *transições temporizadas* na Alínea 5.
    4. **Modo `ALARME` e relógio $t \ge 0$:** a infusão em `ALARME` não é especificada; no FOTS da Alínea 2,
       `ALARME` é modelado sem saídas e com lacete estático (`stutter_alarme`). Quanto a $t$, a condição $t \ge 0$ não resulta
       da negação das guardas, mas é um invariante trivial dos estados alcançáveis ($t = 0$ no início e nos *resets*,
       com $\dot{t} = 1$).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 2: Codificação do autómato híbrido como FOTS (`cria_modelo`)

    ## Estrutura do FOTS $\langle \mathsf{X}, \mathsf{I}, \mathsf{T} \rangle$
    Seguindo o padrão de `declare`, `init` e `trans` das fichas de BMC e sistemas híbridos,
    a função `cria_modelo(P)` recebe um dicionário de parâmetros `P` e devolve o FOTS parametrizado:

    * **Variáveis de estado (`declare(i)`):** cria a $i$-ésima cópia $\mathsf{X}_i$ com o modo discreto
      `m` (tipo `INT` em $\{0,1,2,3\}$: `BASAL=0`, `BOLUS=1`, `SUSP=2`, `ALARME=3`) e as variáveis
      contínuas `G`, `I`, `t` e `r` (tipo `REAL`). A entrada `r` representa a taxa de glicose aplicada
      no passo temporizado que parte do estado atual.
    * **Constantes exatas:** todos os parâmetros numéricos são convertidos com `Fraction` antes de
      passarem a `Real(...)`, incluindo a razão $\frac{a}{b}$ pré-calculada em `Fraction`. Isto evita
      expansões binárias inexatas de *floats* e elimina nós de divisão simbólica, mantendo todas as
      fórmulas em aritmética linear real (LRA).
    * **Predicado inicial (`init(s)`):** impõe `m = BASAL`, `t = 0`, $100 \le G \le 180$ e
      $0 \le I \le 20$.
    * **Relação de transição (`trans(s, p)`):** disjunção `Or(trans_disc(s, p), trans_temp(s, p))`:
      * **Transições não temporizadas (`trans_disc`):** os 5 *switches* entre modos operacionais e a
        entrada em `ALARME` (construídos por `salto`, restringindo a origem a `{BASAL, BOLUS, SUSP}`
        quando $G < 50 \lor G > 300$), mais o lacete absorvente `stutter_alarme` no modo `ALARME`.
        Preservam `G` e `I`, aplicam o *reset* $t' = 0$ quando previsto (mantendo $t' = t$ nos restantes
        casos) e deixam `r` livre (apresentado como `—` nos traços).
      * **Transições temporizadas (`trans_temp`):** apenas nos modos `BASAL` ($u = u_b$), `BOLUS`
        ($u = u_B$) e `SUSP` ($u = 0$). Exigem $0 \le r \le r_{\max}$, aplicam o passo de Euler
        ($G' = G + \Delta(r - aI)$, $I' = I + \Delta(u - bI)$, $t' = t + \Delta$) e impõem a **urgência**,
        negando todas as guardas de saída do modo atual em `s` através de `Not(guarda_ativa(s))`.
    """)


@app.cell
def _():
    # Codificação inteira dos modos
    BASAL = Int(0)
    BOLUS = Int(1)
    SUSP = Int(2)
    ALARME = Int(3)
    NOMES_MODO = {0: "BASAL", 1: "BOLUS", 2: "SUSP", 3: "ALARME"}

    # Parâmetros de referência do enunciado (racionais exatos)
    P_BASE = {
        "Delta": Fraction("10"),
        "a": Fraction("0.02"),
        "b": Fraction("0.05"),
        "u_b": Fraction("1"),
        "u_B": Fraction("3"),
        "r_max": Fraction("1.2"),
        "L_s": Fraction("90"),
        "T_B": Fraction("30"),
        "T_S": Fraction("30"),
    }

    def _para_fraction(v):
        return v if isinstance(v, Fraction) else Fraction(str(v))

    def cria_modelo(P, usa_gp=True):
        """Constrói o FOTS <X, I, T> do pâncreas artificial para o dicionário de parâmetros P.
        Com usa_gp=False, substitui G_p por G nas guardas de suspensão (controlador ingénuo)."""
        P_exato = {k: _para_fraction(v) for k, v in P.items()}
        a_sobre_b_f = P_exato["a"] / P_exato["b"]

        # Constantes exatas em pySMT (evita erros de float e mantém o modelo em LRA)
        Delta = Real(P_exato["Delta"])
        a = Real(P_exato["a"])
        b = Real(P_exato["b"])
        u_b = Real(P_exato["u_b"])
        u_B = Real(P_exato["u_B"])
        r_max = Real(P_exato["r_max"])
        L_s = Real(P_exato["L_s"])
        T_B = Real(P_exato["T_B"])
        T_S = Real(P_exato["T_S"])
        a_sobre_b = Real(a_sobre_b_f)

        def declare(i):
            """Cria a i-ésima cópia das variáveis de estado X_i = (m, G, I, t, r)."""
            return {
                "m": Symbol(f"m{i}", INT),
                "G": Symbol(f"G{i}", REAL),
                "I": Symbol(f"I{i}", REAL),
                "t": Symbol(f"t{i}", REAL),
                "r": Symbol(f"r{i}", REAL),
            }

        def Gp(s):
            """Glicose prevista: G_p = G - (a/b) * I."""
            return Minus(s["G"], Times(a_sobre_b, s["I"]))

        def init(s):
            """Estado inicial: BASAL, t = 0, G in [100, 180], I in [0, 20]."""
            return And(
                Equals(s["m"], BASAL),
                Equals(s["t"], Real(0)),
                GE(s["G"], Real(100)),
                LE(s["G"], Real(180)),
                GE(s["I"], Real(0)),
                LE(s["I"], Real(20)),
            )

        # Guardas das transições discretas (avaliadas no estado de partida s)
        def var_susp(s):
            return Gp(s) if usa_gp else s["G"]

        def g_basal_susp(s):
            return LT(var_susp(s), L_s)

        def g_basal_bolus(s):
            return And(GT(s["G"], Real(180)), GE(Gp(s), L_s))

        def g_bolus_susp(s):
            return LT(var_susp(s), L_s)

        def g_bolus_basal(s):
            return Or(GE(s["t"], T_B), LE(s["G"], Real(140)))

        def g_susp_basal(s):
            return And(GT(s["G"], Real(100)), GE(s["t"], T_S))

        def g_alarme(s):
            return Or(LT(s["G"], Real(50)), GT(s["G"], Real(300)))

        def guarda_ativa(s):
            """Verdadeiro se alguma guarda de saída do modo atual estiver ativa."""
            return Or(
                And(Equals(s["m"], BASAL), Or(g_basal_susp(s), g_basal_bolus(s), g_alarme(s))),
                And(Equals(s["m"], BOLUS), Or(g_bolus_susp(s), g_bolus_basal(s), g_alarme(s))),
                And(Equals(s["m"], SUSP), Or(g_susp_basal(s), g_alarme(s))),
            )

        # 1. Transições não temporizadas (mudanças de modo + stuttering em ALARME)
        def salto(s, p, orig, dest, guarda, reset_t=False):
            cond_orig = (
                Or(Equals(s["m"], BASAL), Equals(s["m"], BOLUS), Equals(s["m"], SUSP))
                if orig is None
                else Equals(s["m"], orig)
            )
            cond_t = Equals(p["t"], Real(0)) if reset_t else Equals(p["t"], s["t"])
            return And(
                cond_orig,
                guarda(s),
                Equals(p["m"], dest),
                Equals(p["G"], s["G"]),
                Equals(p["I"], s["I"]),
                cond_t,
            )

        def stutter_alarme(s, p):
            """ALARME é absorvente: permanece no mesmo estado sem evoluir no tempo."""
            return And(
                Equals(s["m"], ALARME),
                Equals(p["m"], ALARME),
                Equals(p["G"], s["G"]),
                Equals(p["I"], s["I"]),
                Equals(p["t"], s["t"]),
            )

        def trans_disc(s, p):
            return Or(
                salto(s, p, BASAL, SUSP, g_basal_susp, reset_t=True),
                salto(s, p, BASAL, BOLUS, g_basal_bolus, reset_t=True),
                salto(s, p, BOLUS, SUSP, g_bolus_susp, reset_t=True),
                salto(s, p, BOLUS, BASAL, g_bolus_basal, reset_t=False),
                salto(s, p, SUSP, BASAL, g_susp_basal, reset_t=False),
                salto(s, p, None, ALARME, g_alarme, reset_t=False),
                stutter_alarme(s, p),
            )

        # 2. Transições temporizadas (um passo de Euler, com urgência)
        def euler(s, p, u):
            """Passo de Euler de duração Delta usando a entrada r = s['r'] in [0, r_max]."""
            return And(
                Equals(p["m"], s["m"]),
                GE(s["r"], Real(0)),
                LE(s["r"], r_max),
                Equals(p["G"], Plus(s["G"], Times(Delta, Minus(s["r"], Times(a, s["I"]))))),
                Equals(p["I"], Plus(s["I"], Times(Delta, Minus(u, Times(b, s["I"]))))),
                Equals(p["t"], Plus(s["t"], Delta)),
            )

        def trans_temp(s, p):
            return And(
                Not(guarda_ativa(s)),
                Or(
                    And(Equals(s["m"], BASAL), euler(s, p, u_b)),
                    And(Equals(s["m"], BOLUS), euler(s, p, u_B)),
                    And(Equals(s["m"], SUSP), euler(s, p, Real(0))),
                ),
            )

        # Relação de transição total T(X, X')
        def trans(s, p):
            return Or(trans_disc(s, p), trans_temp(s, p))

        return {
            "P": P_exato,
            "consts": {
                "Delta": Delta,
                "a": a,
                "b": b,
                "u_b": u_b,
                "u_B": u_B,
                "r_max": r_max,
                "L_s": L_s,
                "T_B": T_B,
                "T_S": T_S,
                "a_sobre_b": a_sobre_b,
                "a_sobre_b_frac": a_sobre_b_f,
            },
            "declare": declare,
            "Gp": Gp,
            "init": init,
            "guarda_ativa": guarda_ativa,
            "guardas": {
                "basal_susp": g_basal_susp,
                "basal_bolus": g_basal_bolus,
                "bolus_susp": g_bolus_susp,
                "bolus_basal": g_bolus_basal,
                "susp_basal": g_susp_basal,
                "alarme": g_alarme,
            },
            "trans_disc": trans_disc,
            "trans_temp": trans_temp,
            "trans": trans,
        }

    return ALARME, BASAL, BOLUS, NOMES_MODO, P_BASE, SUSP, cria_modelo


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`guarda_ativa(s)`** agrega a disjunção das guardas de saída de cada modo não absorvente
      (`BASAL`, `BOLUS`, `SUSP`), reutilizando exatamente as funções das transições discretas para
      garantir coerência com os invariantes da Alínea 1.
    * **`trans_disc(s, p)`** reúne as 6 mudanças de modo da tabela (com `reset_t=True` apenas em
      `BASAL → SUSP`, `BASAL → BOLUS` e `BOLUS → SUSP`, preservando sempre $G$ e $I$) e o
      *stuttering* em `ALARME`. Na transição `qualquer → ALARME`, a origem é restringida a
      `{BASAL, BOLUS, SUSP}` para não admitir códigos de modo inválidos em provas indutivas.
    * **`trans_temp(s, p)`** exige `Not(guarda_ativa(s))` (urgência explícita) e aplica um passo
      de Euler com `s["r"] ∈ [0, r_max]`. Como `ALARME` não entra em `trans_temp`, um passo
      temporizado avança sempre `t' = t + Δ` e mantém o modo.
    * **`cria_modelo(P)`** devolve um dicionário com `declare`, `init`, `trans`, `trans_disc`,
      `trans_temp`, `Gp`, `guarda_ativa`, `guardas`, `P` e `consts`. Assim, as Alíneas 3–6 e a
      validação automática partilham a mesma definição do FOTS, bastando alterar `P` para reparametrizar.
    * **`usa_gp=True`:** por defeito usa $G_p$ nas guardas de suspensão (`BASAL → SUSP` e
        `BOLUS → SUSP`), mantendo inalteradas as Alíneas 2–6; passando `usa_gp=False`, substitui
        $G_p$ por $G$ via `var_susp`, reutilizando o mesmo FOTS no Bónus 2.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes do FOTS (`cria_modelo`)
    """)


@app.cell
def _(ALARME, BASAL, BOLUS, P_BASE, SUSP, cria_modelo):
    def _sat(fml):
        with Solver(name="z3") as slv:
            slv.add_assertion(fml)
            return slv.solve()

    def _fixa(s, m, G, I, t, r=None):
        conds = [
            Equals(s["m"], m),
            Equals(s["G"], Real(Fraction(str(G)))),
            Equals(s["I"], Real(Fraction(str(I)))),
            Equals(s["t"], Real(Fraction(str(t)))),
        ]
        if r is not None:
            conds.append(Equals(s["r"], Real(Fraction(str(r)))))
        return And(conds)

    def testa_fots():
        M = cria_modelo(P_BASE)
        s = M["declare"](0)
        p = M["declare"](1)

        # 1. BASAL -> BOLUS com G=190, I=0, t=5: urgente e reset t'=0
        st1 = _fixa(s, BASAL, 190, 0, 5)
        alvo1 = _fixa(p, BOLUS, 190, 0, 0)
        assert not _sat(And(st1, M["trans_temp"](s, p))), "Urgência violada em BASAL->BOLUS"
        assert _sat(And(st1, M["trans_disc"](s, p)))
        assert not _sat(And(st1, M["trans_disc"](s, p), Not(alvo1))), "Transição BASAL->BOLUS incorreta"
        print("1. BASAL -> BOLUS (G=190, I=0, t=5): urgente, reset t'=0  [OK]")

        # 2. Passo temporizado em BASAL: G=120, I=10, t=0, r=1 -> G'=128, I'=15, t'=10
        st2 = _fixa(s, BASAL, 120, 10, 0, r=1)
        alvo2 = _fixa(p, BASAL, 128, 15, 10)
        assert not _sat(And(st2, M["trans_disc"](s, p))), "Não devia haver guarda ativa"
        assert _sat(And(st2, M["trans_temp"](s, p), alvo2))
        assert not _sat(And(st2, M["trans_temp"](s, p), Not(alvo2))), "Passo de Euler incorreto"
        print("2. Euler em BASAL (120, 10, t=0, r=1) -> (128, 15, t'=10)  [OK]")

        # 3. Urgência em BASAL -> SUSP: G=95, I=20 => G_p = 87 < 90
        st3 = _fixa(s, BASAL, 95, 20, 7)
        alvo3 = _fixa(p, SUSP, 95, 20, 0)
        assert not _sat(And(st3, M["trans_temp"](s, p))), "Urgência violada em BASAL->SUSP"
        assert _sat(And(st3, M["trans_disc"](s, p)))
        assert not _sat(And(st3, M["trans_disc"](s, p), Not(alvo3)))
        print("3. BASAL -> SUSP (G=95, I=20, Gp=87<90): urgente, reset t'=0  [OK]")

        # 4. ALARME absorvente (stuttering) e sem transição temporizada
        st4 = _fixa(s, ALARME, 45, 10, 20)
        alvo4 = _fixa(p, ALARME, 45, 10, 20)
        assert not _sat(And(st4, M["trans_temp"](s, p)))
        assert _sat(And(st4, M["trans_disc"](s, p)))
        assert not _sat(And(st4, M["trans_disc"](s, p), Not(alvo4)))
        print("4. ALARME (G=45, I=10, t=20): sem timed, mantém estado  [OK]")

        # 5. Reparametrização: com L_s = 72, G_p = 87 >= 72 permite avançar o tempo
        M72 = cria_modelo({**P_BASE, "L_s": Fraction("72")})
        s72, p72 = M72["declare"](0), M72["declare"](1)
        assert _sat(And(_fixa(s72, BASAL, 95, 20, 7), M72["trans_temp"](s72, p72)))
        print("5. Reparametrização (L_s=72, Gp=87): trans_temp permitido  [OK]")

        # 6. BOLUS -> BASAL por tempo (t >= T_B), urgente e sem reset de t
        st6 = _fixa(s, BOLUS, 200, 10, 30)
        alvo6 = _fixa(p, BASAL, 200, 10, 30)
        assert not _sat(And(st6, M["trans_temp"](s, p))), "Urgência violada em BOLUS->BASAL"
        assert _sat(And(st6, M["trans_disc"](s, p)))
        assert not _sat(And(st6, M["trans_disc"](s, p), Not(alvo6))), "Transição BOLUS->BASAL incorreta"
        print("6. BOLUS -> BASAL (G=200, I=10, t=30): urgente, sem reset  [OK]")

        # 7. SUSP -> BASAL (G > 100 e t >= T_S), urgente e sem reset de t
        st7 = _fixa(s, SUSP, 110, 10, 30)
        alvo7 = _fixa(p, BASAL, 110, 10, 30)
        assert not _sat(And(st7, M["trans_temp"](s, p))), "Urgência violada em SUSP->BASAL"
        assert _sat(And(st7, M["trans_disc"](s, p)))
        assert not _sat(And(st7, M["trans_disc"](s, p), Not(alvo7))), "Transição SUSP->BASAL incorreta"
        print("7. SUSP -> BASAL (G=110, I=10, t=30): urgente, sem reset  [OK]")

        # 8. Entrada em ALARME (G < 50 e G > 300)
        # Usa-se SUSP com t < T_S para que g_alarme seja a única guarda ativa (sem sobreposição)
        for G_ext in (45, 310):
            st8 = _fixa(s, SUSP, G_ext, 0, 10)
            alvo8 = _fixa(p, ALARME, G_ext, 0, 10)
            assert not _sat(And(st8, M["trans_temp"](s, p))), f"Urgência violada para ALARME (G={G_ext})"
            assert _sat(And(st8, M["trans_disc"](s, p)))
            assert not _sat(And(st8, M["trans_disc"](s, p), Not(alvo8))), f"Entrada em ALARME incorreta (G={G_ext})"
        print("8. SUSP -> ALARME (G=45 e G=310, t=10): urgente, sem reset  [OK]")

        # 9. Rejeição de r fora de [0, r_max] nas transições temporizadas
        for r_inv in ("-0.1", "1.5"):
            st9 = _fixa(s, BASAL, 120, 10, 0, r=r_inv)
            assert not _sat(And(st9, M["trans_temp"](s, p))), f"r={r_inv} devia ser rejeitado"
        print("9. Rejeição de r fora de [0, r_max] (-0.1 e 1.5)  [OK]")

        # 10. Euler em BOLUS (u_B = 3) e em SUSP (u = 0)
        st10b = _fixa(s, BOLUS, 190, 10, 0, r=0)
        alvo10b = _fixa(p, BOLUS, 188, 35, 10)
        assert not _sat(And(st10b, M["trans_disc"](s, p)))
        assert _sat(And(st10b, M["trans_temp"](s, p), alvo10b))
        assert not _sat(And(st10b, M["trans_temp"](s, p), Not(alvo10b)))
        st10s = _fixa(s, SUSP, 90, 10, 0, r=0)
        alvo10s = _fixa(p, SUSP, 88, 5, 10)
        assert not _sat(And(st10s, M["trans_disc"](s, p)))
        assert _sat(And(st10s, M["trans_temp"](s, p), alvo10s))
        assert not _sat(And(st10s, M["trans_temp"](s, p), Not(alvo10s)))
        print("10. Euler (r=0) em BOLUS (190,10,0 -> 188,35,10) e SUSP (90,10,0 -> 88,5,10)  [OK]")

        # 11. Predicado inicial init(s)
        for valid in (
            (BASAL, 100, 0, 0), (BASAL, 100, 20, 0),
            (BASAL, 180, 0, 0), (BASAL, 180, 20, 0),
        ):
            assert _sat(And(_fixa(s, *valid), M["init"](s)))
        for invalid in (
            (BOLUS, 120, 10, 0), (BASAL, 120, 10, 1),
            (BASAL, 99, 10, 0), (BASAL, 181, 10, 0),
            (BASAL, 120, -1, 0), (BASAL, 120, 21, 0),
        ):
            assert not _sat(And(_fixa(s, *invalid), M["init"](s)))
        print("11. init(s): 4 cantos aceites e 6 inválidos rejeitados  [OK]")

        # 12. BOLUS -> SUSP (I=200 isola g_bolus_susp sem sobrepor g_bolus_basal)
        st12 = _fixa(s, BOLUS, 150, 200, 10)
        alvo12 = _fixa(p, SUSP, 150, 200, 0)
        assert not _sat(And(st12, M["trans_temp"](s, p)))
        assert _sat(And(st12, M["trans_disc"](s, p)))
        assert not _sat(And(st12, M["trans_disc"](s, p), Not(alvo12)))
        print("12. BOLUS -> SUSP (G=150, I=200, Gp=70<90): urgente, reset t'=0  [OK]")

        # 13. BOLUS -> BASAL por glicose (G <= 140, com t < T_B), sem reset
        st13 = _fixa(s, BOLUS, 140, 10, 10)
        alvo13 = _fixa(p, BASAL, 140, 10, 10)
        assert not _sat(And(st13, M["trans_temp"](s, p)))
        assert _sat(And(st13, M["trans_disc"](s, p)))
        assert not _sat(And(st13, M["trans_disc"](s, p), Not(alvo13)))
        print("13. BOLUS -> BASAL (G=140, I=10, t=10): urgente, sem reset  [OK]")

    testa_fots()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    Usam-se `_sat(fml)` (satisfazibilidade no Z3) e `_fixa(s, m, G, I, t, r)` (estado concreto em `Fraction`). A exclusividade de cada destino é verificada exigindo que `And(estado, transicao, Not(alvo))` seja insatisfazível.

    1. **`BASAL → BOLUS`:** com $(G, I, t) = (190, 0, 5)$ ($G_p = 190 \ge 90$), `trans_temp` é bloqueada e `trans_disc` força `BOLUS` com *reset* $t'=0$.
    2. **Euler em `BASAL`:** com $(G, I, t, r) = (120, 10, 0, 1)$ ($G_p = 116 \ge 90$), não há guarda ativa e o único sucessor temporizado é $(128, 15, 10)$.
    3. **`BASAL → SUSP`:** com $(G, I, t) = (95, 20, 7)$ ($G_p = 87 < 90$), `trans_temp` é bloqueada e `trans_disc` força `SUSP` com *reset* $t'=0$.
    4. **`ALARME` absorvente:** com $(G, I, t) = (45, 10, 20)$, não há passo temporizado e `trans_disc` permite apenas manter o estado.
    5. **Reparametrização ($L_s = 72$):** no mesmo estado do teste 3 ($G_p = 87$), agora vale $G_p \ge 72$, pelo que `trans_temp` passa a ser satisfazível.
    6. **`BOLUS → BASAL`:** com $(G, I, t) = (200, 10, 30)$ ($G_p = 196 \ge 90$), a guarda $t \ge T_B$ bloqueia `trans_temp` e força `BASAL` preservando $t' = 30$ (sem *reset*).
    7. **`SUSP → BASAL`:** com $(G, I, t) = (110, 10, 30)$, a guarda $G > 100 \land t \ge T_S$ bloqueia `trans_temp` e força `BASAL` preservando $t' = 30$.
    8. **Entrada em `ALARME`:** em `SUSP` com $t = 10 < T_S$, tanto $G = 45$ como $G = 310$ ativam exclusivamente `g_alarme`, bloqueando `trans_temp` e levando apenas a `ALARME` sem *reset*.
    9. **Domínio de $r$:** no estado válido de `BASAL` $(120, 10, 0)$, os valores $r = -0{,}1$ e $r = 1{,}5$ tornam `trans_temp` insatisfazível.
    10. **Euler em `BOLUS` e `SUSP`:** confirma as restantes taxas de infusão ($u_B = 3$ e $u = 0$), obtendo $(188, 35, 10)$ a partir de $(190, 10, 0)$ em `BOLUS` e $(88, 5, 10)$ a partir de $(90, 10, 0)$ em `SUSP`, ambos com $r = 0$.
    11. **`init(s)`:** aceita os extremos válidos em `BASAL` ($t = 0$, $G \in \{100, 180\}$, $I \in \{0, 20\}$) e rejeita modo diferente de `BASAL`, $t \neq 0$ ou valores de $G$ e $I$ fora dos intervalos permitidos.
    12. **`BOLUS → SUSP`:** com $(G, I, t) = (150, 200, 10)$ ($G_p = 70 < 90$; $I$ alto para isolar `g_bolus_susp` sem ativar `g_bolus_basal`), `trans_temp` é bloqueada e `trans_disc` força `SUSP` com *reset* $t' = 0$.
    13. **`BOLUS → BASAL` ($G \le 140$):** com $(G, I, t) = (140, 10, 10)$ ($G_p = 136 \ge 90$ e $t < T_B$), a igualdade $G = 140$ bloqueia `trans_temp` e força `BASAL` preservando $t' = 10$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 3: Bounded Model Checking (`bmc`)

    ## Verificação incremental até $K$ transições
    Dado um FOTS $\langle \mathsf{X}, \mathsf{I}, \mathsf{T} \rangle$ devolvido por `cria_modelo(P)` e uma propriedade de segurança $\mathsf{prop}(\mathsf{X})$, o *Bounded Model Checking* verifica se existe algum traço de comprimento $k \le K$ que atinja um estado onde $\neg\mathsf{prop}(\mathsf{X}_k)$:

    $$\mathsf{I}(\mathsf{X}_0) \;\land\; \bigwedge_{i=0}^{k-1} \mathsf{T}(\mathsf{X}_i, \mathsf{X}_{i+1}) \;\land\; \neg\mathsf{prop}(\mathsf{X}_k)$$

    Em vez de recriar o *solver* a cada profundidade, `bmc(modelo, prop, K)` mantém um único *solver* Z3 e avança de $k = 0$ até $k = K$ usando `push()` e `pop()`:

    1. Antes do ciclo, afirma $\mathsf{I}(\mathsf{X}_0)$.
    2. Em cada passo $k > 0$, acrescenta de forma permanente $\mathsf{T}(\mathsf{X}_{k-1}, \mathsf{X}_k)$.
    3. Faz `push()`, afirma $\neg\mathsf{prop}(\mathsf{X}_k)$ e testa satisfazibilidade; se for `sat`, extrai o traço exato e devolve `(k, traco)`; caso contrário faz `pop()` e continua.

    Se nenhuma profundidade até $K$ for satisfazível, devolve `None`. As duas propriedades verificadas com `P_BASE` e $K = 20$ são:
    * **Hipoglicemia:** $G \ge 70$;
    * **Alarme:** `m != ALARME`.
    """)


@app.cell
def _(NOMES_MODO):
    def _sat_bmc(fml):
        with Solver(name="z3") as slv:
            slv.add_assertion(fml)
            return slv.solve()

    def _fixa_estado(s, est):
        return And(
            Equals(s["m"], Int(est["m"])),
            Equals(s["G"], Real(est["G"])),
            Equals(s["I"], Real(est["I"])),
            Equals(s["t"], Real(est["t"])),
            Equals(s["r"], Real(est["r"])),
        )

    def _classifica_passo(modelo, est, est_next):
        """Devolve 'disc', 'temp' ou None consoante o tipo de transição satisfeita."""
        s = modelo["declare"](0)
        p = modelo["declare"](1)
        par = And(_fixa_estado(s, est), _fixa_estado(p, est_next))
        if _sat_bmc(And(par, modelo["trans_disc"](s, p))):
            return "disc"
        if _sat_bmc(And(par, modelo["trans_temp"](s, p))):
            return "temp"
        return None

    def extrai_traco(model, estados):
        """Extrai valores exatos do modelo (Fraction para REAL, int para INT)."""
        return [
            {nome: model.get_py_value(var) for nome, var in st.items()}
            for st in estados
        ]

    def valida_traco(modelo, traco, init_fn=None):
        """Verifica que o traço é válido no FOTS e respeita a urgência das guardas.
        Devolve a lista com o tipo de cada passo ('disc' ou 'temp')."""
        assert len(traco) >= 1, "Traço vazio"
        s = modelo["declare"](0)
        p = modelo["declare"](1)
        ini = modelo["init"] if init_fn is None else init_fn

        assert _sat_bmc(And(_fixa_estado(s, traco[0]), ini(s))), (
            "Estado inicial não satisfaz o predicado inicial"
        )

        tipos = []
        for i in range(len(traco) - 1):
            fs = _fixa_estado(s, traco[i])
            fp = _fixa_estado(p, traco[i + 1])
            par = And(fs, fp)

            e_disc = _sat_bmc(And(par, modelo["trans_disc"](s, p)))
            e_temp = _sat_bmc(And(par, modelo["trans_temp"](s, p)))
            assert e_disc or e_temp, f"Passo {i} -> {i + 1} não satisfaz T"
            assert not (e_disc and e_temp), f"Passo {i} -> {i + 1} ambíguo (disc e temp)"

            if e_temp:
                assert not _sat_bmc(And(fs, modelo["guarda_ativa"](s))), (
                    f"Urgência violada no passo temporizado {i} -> {i + 1}"
                )
                tipos.append("temp")
            else:
                tipos.append("disc")

        return tipos

    def imprime_traco(modelo, traco, tipos=None):
        """Imprime um traço em formato tabular (REAL convertido para float apenas na exibição)."""
        if tipos is None:
            tipos = [
                _classifica_passo(modelo, traco[i], traco[i + 1])
                for i in range(len(traco) - 1)
            ]
        a_sobre_b = modelo["consts"]["a_sobre_b_frac"]
        print(
            f"{'i':>2} | {'passo':<5} | {'modo':<6} | "
            f"{'G':>7} | {'I':>6} | {'G_p':>7} | {'t':>5} | {'r':>5}"
        )
        print("-" * 64)
        for i, est in enumerate(traco):
            if i < len(traco) - 1:
                tipo = tipos[i] or "invál"
                r_txt = f"{float(est['r']):>5.2f}" if tipo == "temp" else "    —"
            else:
                tipo = "final"
                r_txt = "    —"
            gp_val = est["G"] - a_sobre_b * est["I"]
            modo_txt = NOMES_MODO.get(est["m"], str(est["m"]))
            print(
                f"{i:>2} | {tipo:<5} | {modo_txt:<6} | "
                f"{float(est['G']):>7.2f} | {float(est['I']):>6.2f} | "
                f"{float(gp_val):>7.2f} | {float(est['t']):>5.1f} | {r_txt}"
            )

    def bmc(modelo, prop, K):
        """BMC incremental até K transições. Devolve (k, traco) ou None."""
        declare = modelo["declare"]
        init = modelo["init"]
        trans = modelo["trans"]

        with Solver(name="z3") as slv:
            estados = [declare(0)]
            slv.add_assertion(init(estados[0]))

            for k in range(K + 1):
                if k > 0:
                    estados.append(declare(k))
                    slv.add_assertion(trans(estados[k - 1], estados[k]))

                slv.push()
                slv.add_assertion(Not(prop(estados[k])))
                if slv.solve():
                    traco = extrai_traco(slv.get_model(), estados)
                    slv.pop()
                    return k, traco
                slv.pop()

        return None

    return bmc, extrai_traco, imprime_traco, valida_traco


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`bmc(modelo, prop, K)`:** faz verificação incremental de $k = 0$ até $K$ com `push()`/`pop()`,
      acrescentando $\mathsf{T}(\mathsf{X}_{k-1}, \mathsf{X}_k)$ uma só vez por profundidade e testando
      $\neg\mathsf{prop}(\mathsf{X}_k)$ num contexto temporário. Devolve `(k, traco)` no primeiro
      contraexemplo encontrado, ou `None`.
    * **`extrai_traco(model, estados)`:** usa `get_py_value` para obter os valores exatos do Z3
      (`Fraction` para variáveis `REAL` e `int` para `INT`), preservando a precisão racional na
      validação posterior.
    * **`valida_traco(modelo, traco, init_fn=None)`:** confirma de forma independente que o estado
      inicial satisfaz `init_fn` (por defeito `modelo["init"]`), que cada par consecutivo satisfaz
      exatamente uma das relações `trans_disc` ou `trans_temp` (são disjuntas) e que nenhum passo
      temporizado parte de um estado com `guarda_ativa(s)` verdadeira (redundância defensiva, pois
      `trans_temp` já impõe `Not(guarda_ativa(s))`). Devolve `tipos`, reaproveitado
      por `imprime_traco` e pela Alínea 5.
    * **`imprime_traco(modelo, traco, tipos=None)`:** apresenta o traço em tabela com modo, $G$, $I$,
      $G_p$, $t$ e $r$ (convertidos para `float` apenas na impressão; nos passos discretos `r` aparece
      como `—`, pois não intervém na transição).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes do BMC (`K = 20`)
    """)


@app.cell
def _(ALARME, BOLUS, P_BASE, bmc, cria_modelo, imprime_traco, valida_traco):
    def testa_bmc():
        M = cria_modelo(P_BASE)
        K = 20

        # 1. Propriedades obrigatórias com P_BASE até K = 20
        props = [
            ("G >= 70 (sem hipoglicemia)", lambda s: GE(s["G"], Real(70))),
            ("m != ALARME (alarme inalcançável)", lambda s: Not(Equals(s["m"], ALARME))),
        ]
        print(f"=== BMC com P_BASE (L_s = {P_BASE['L_s']}, K = {K}) ===")
        for nome, prop in props:
            t0 = time.time()
            res = bmc(M, prop, K)
            dt = time.time() - t0
            assert res is None, f"Violação inesperada de '{nome}' em k={res[0]}"
            print(f"  {nome:<36} -> None (seguro até {K} passos) [{dt:.3f} s]")

        # 2. Sanity check: propriedade alcançável (entrar em BOLUS) exercita extração/validação/impressão
        print("\n=== Sanity check: BMC para m != BOLUS (espera-se k = 2) ===")
        res_b = bmc(M, lambda s: Not(Equals(s["m"], BOLUS)), 10)
        assert res_b is not None, "Deveria encontrar um traço até BOLUS"
        k_b, traco_b = res_b
        tipos_b = valida_traco(M, traco_b)
        assert k_b == 2 and tipos_b == ["temp", "disc"], (k_b, tipos_b)
        imprime_traco(M, traco_b, tipos_b)
        print(f"Traço até BOLUS validado (k={k_b}, tipos={tipos_b})  [OK]")

        # 3. Testes negativos de valida_traco: estado inicial inválido e violação de urgência
        s0_mau = {**traco_b[0], "m": 1}  # BOLUS não é modo inicial
        rejeitou = False
        try:
            valida_traco(M, [s0_mau])
        except AssertionError as e:
            rejeitou = True
            assert "inicial" in str(e).lower()
        assert rejeitou, "valida_traco devia rejeitar estado inicial inválido"

        s1_urg = {**traco_b[1], "r": Fraction("0")}  # r em [0, r_max], mas g_basal_bolus ativa
        s2_euler = {
            "m": 0,
            "G": s1_urg["G"] - Fraction("0.2") * s1_urg["I"],
            "I": Fraction("0.5") * s1_urg["I"] + Fraction("10"),
            "t": s1_urg["t"] + Fraction("10"),
            "r": Fraction("0"),
        }
        rejeitou = False
        try:
            valida_traco(M, [traco_b[0], s1_urg, s2_euler])
        except AssertionError as e:
            rejeitou = True
            assert "não satisfaz T" in str(e)
        assert rejeitou, "valida_traco devia rejeitar passo temporizado com guarda ativa"
        print("Testes negativos de valida_traco (init inválido e passo sem urgência)  [OK]")

    testa_bmc()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    1. **Propriedades de segurança ($K = 20$):** `bmc` devolve `None` tanto para $G \ge 70$ como para
       `m != ALARME` em todos os traços com até 20 transições, registando o tempo de execução de cada
       verificação.
    2. **Caminho até `BOLUS` (*sanity check*):** para confirmar que `extrai_traco`, `valida_traco` e
       `imprime_traco` funcionam antes da Alínea 6, verifica-se a propriedade `m != BOLUS`. Como no
       estado inicial vale $100 \le G \le 180$ e $G_p \ge 100 - 0{,}4 \cdot 20 = 92 \ge 90$, nenhuma
       guarda está ativa em $k = 0$: o primeiro passo tem de ser temporizado em `BASAL` (`temp`) e o
       segundo salta para `BOLUS` (`disc`), pelo que `k = 2` e `tipos = ["temp", "disc"]`.
    3. **Testes negativos de `valida_traco`:** confirmam que o validador rejeita um estado inicial
       fora de `BASAL` e um passo de Euler forçado a partir de um estado de `BASAL` com a guarda
       `BASAL → BOLUS` ativa.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 4: $k$-indução e Invariante Indutivo

    ## Porque é que a $k$-indução falha para $G \ge 70$
    No passo indutivo, a $k$-indução parte de um estado arbitrário $\mathsf{X}_0$ que apenas
    satisfaz $G \ge 70$ — sem saber que veio de $\mathsf{I}$. Como $G \ge 70$ não impõe limite
    inferior a $G_p$ nem limite superior a $I$, o *solver* pode escolher um estado inicial
    **inalcançável** (por exemplo, em `SUSP` com $t < T_S$ e $G_p < 70$, com insulina moderada ou
    elevada) tal que $G$ se mantém $\ge 70$ nos primeiros $k$ estados e desce abaixo de $70$ no
    último passo.

    ## Evolução de $G_p$ e construção do invariante indutivo
    Num passo temporizado de Euler ($G' = G + \Delta(r - aI)$ e $I' = I + \Delta(u - bI)$),
    os termos em $I$ cancelam-se na glicose prevista $G_p = G - \frac{a}{b}I$:

    $$G_p' = G_p + \Delta\left(r - \frac{a}{b}\,u\right)$$

    Com `P_BASE` ($\Delta = 10$, $\frac{a}{b} = 0{,}4$, $r \in [0, 1{,}2]$, $L_s = 90$):
    * **`BASAL` ($u = 1$):** $G_p' = G_p + 10r - 4 \in [G_p - 4,\, G_p + 8]$.
    * **`BOLUS` ($u = 3$):** $G_p' = G_p + 10r - 12 \in [G_p - 12,\, G_p]$.
    * **`SUSP` ($u = 0$):** $G_p' = G_p + 10r \in [G_p,\, G_p + 12]$.

    A partir destas equações, para os parâmetros `P_BASE`, obtém-se o invariante $\mathsf{inv}$:
    * **Modos e relógio:** $m \in \{\mathsf{BASAL}, \mathsf{BOLUS}, \mathsf{SUSP}\}$ (exclui `ALARME`) e $t \ge 0$.
    * **Insulina ativa:** $0 \le I \le 60$, pois $I' = 0{,}5\,I + 10u$ com $u \le u_B = 3$ tem ponto fixo $u_B/b = 60$ (e inicialmente $I \in [0, 20]$).
    * **Limite inferior de $G_p$:** $G_p \ge 78$ ($L_s - \Delta\frac{a}{b}u_B = 90 - 12$). Como $I \ge 0$, implica $G \ge G_p \ge 78 \ge 70$.
    * **Limite superior de $G_p$:** $G_p \le 188$ ($180 + \Delta(r_{\max} - \frac{a}{b}u_b) = 180 + 8$). A preservação resulta de cada modo: em `BASAL`, a urgência ($\neg(G_p < 90) \land \neg(G > 180 \land G_p \ge 90)$) força $G \le 180$ e, como $I \ge 0$, $G_p \le G \le 180 \implies G_p' \le 188$; em `BOLUS`, $G_p' \le G_p \le 188$; em `SUSP`, a restrição temporal abaixo garante $G_p < 138$ (se $t < 40$) ou $G_p \le 112$ (se $t \ge 40$), pelo que $G_p' < 150 \le 188$. Juntamente com $I \le 60$, este limite implica $G = G_p + 0{,}4I \le 212 \le 300$, bloqueando a entrada em `ALARME` por hiperglicemia (e $G \ge G_p \ge 78 \ge 50$ bloqueia $G < 50$).
    * **Controlo de $G_p$ em `SUSP`:** ao entrar em `SUSP` vale $G_p < 90$ e $t = 0$, e $G_p$ sobe no máximo $r_{\max} = 1{,}2$ por minuto até $t \ge T_S = 30$; como no passo indutivo $t \in \mathbb{R}$ pode ser $29{,}9$ e saltar para $t' = 39{,}9$, usa-se o limiar $T_S + \Delta = 40$:
      $$(t < 40 \to G_p \le 90 + 1{,}2\,t) \;\land\; (t \ge 40 \to G_p \le 112)$$
      (onde $112 = 100 + \Delta\,r_{\max}$ cobre os passos temporizados em `SUSP` com $t \ge 30$, em que a urgência força $G \le 100$).
    """)


@app.cell
def _(BASAL, BOLUS, SUSP, bmc, extrai_traco):
    def k_inducao(modelo, prop, k):
        """Verifica prop por k-indução (k >= 1) sobre o FOTS devolvido por cria_modelo."""
        assert k >= 1, "k tem de ser >= 1"
        declare = modelo["declare"]
        trans = modelo["trans"]

        # Caso base: prop vale nos primeiros k estados (k - 1 transições) a partir de init
        res_base = bmc(modelo, prop, k - 1)
        base_ok = res_base is None
        ce_base = None if base_ok else res_base[1]

        # Passo indutivo: k transições a partir de um estado arbitrário
        estados = [declare(i) for i in range(k + 1)]
        step_ok = True
        ce_step = None
        with Solver(name="z3") as slv:
            for i in range(k):
                slv.add_assertion(trans(estados[i], estados[i + 1]))
                slv.add_assertion(prop(estados[i]))
            slv.add_assertion(Not(prop(estados[k])))
            if slv.solve():
                step_ok = False
                ce_step = extrai_traco(slv.get_model(), estados)

        return {
            "provado": base_ok and step_ok,
            "base_ok": base_ok,
            "step_ok": step_ok,
            "ce_base": ce_base,
            "ce_step": ce_step,
        }

    def e_invariante(modelo, inv, prop=None):
        """Verifica I -> inv, inv /\\ T -> inv' e (opcionalmente) inv -> prop."""
        declare = modelo["declare"]
        init = modelo["init"]
        trans = modelo["trans"]
        s0, s1 = declare(0), declare(1)

        base_ok, ce_base = True, None
        with Solver(name="z3") as slv:
            slv.add_assertion(And(init(s0), Not(inv(s0))))
            if slv.solve():
                base_ok = False
                ce_base = extrai_traco(slv.get_model(), [s0])

        step_ok, ce_step = True, None
        with Solver(name="z3") as slv:
            slv.add_assertion(And(inv(s0), trans(s0, s1), Not(inv(s1))))
            if slv.solve():
                step_ok = False
                ce_step = extrai_traco(slv.get_model(), [s0, s1])

        prop_ok, ce_prop = None, None
        if prop is not None:
            with Solver(name="z3") as slv:
                slv.add_assertion(And(inv(s0), Not(prop(s0))))
                if slv.solve():
                    prop_ok = False
                    ce_prop = extrai_traco(slv.get_model(), [s0])
                else:
                    prop_ok = True

        return {
            "valido": base_ok and step_ok and (prop_ok is not False),
            "iniciacao": base_ok,
            "preservacao": step_ok,
            "implica_prop": prop_ok,
            "ce_iniciacao": ce_base,
            "ce_preservacao": ce_step,
            "ce_prop": ce_prop,
        }

    def cria_inv_seguranca(modelo):
        """Constrói o invariante indutivo de segurança para os parâmetros de referência P_BASE."""
        Gp = modelo["Gp"]

        def inv(s):
            m, I, t = s["m"], s["I"], s["t"]
            gp = Gp(s)
            return And(
                Or(Equals(m, BASAL), Equals(m, BOLUS), Equals(m, SUSP)),
                GE(t, Real(0)),
                GE(I, Real(0)),
                LE(I, Real(60)),
                GE(gp, Real(78)),
                LE(gp, Real(188)),
                Implies(
                    Equals(m, SUSP),
                    And(
                        Implies(
                            LT(t, Real(40)),
                            LE(gp, Plus(Real(90), Times(Real(Fraction("1.2")), t))),
                        ),
                        Implies(GE(t, Real(40)), LE(gp, Real(112))),
                    ),
                ),
            )

        return inv

    return cria_inv_seguranca, e_invariante, k_inducao


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`k_inducao(modelo, prop, k)`:** reutiliza `bmc(modelo, prop, k - 1)` da Alínea 3 para o caso base (garantindo que `prop` vale nos primeiros $k$ estados a partir de `init`) e verifica o passo indutivo num único *solver* Z3 com $k + 1$ cópias do estado, impondo $\mathsf{T}(\mathsf{X}_i, \mathsf{X}_{i+1}) \land \mathsf{prop}(\mathsf{X}_i)$ para $i = 0, \dots, k - 1$ e $\neg\mathsf{prop}(\mathsf{X}_k)$, sem exigir `init`. Devolve um dicionário com `provado`, `base_ok`, `step_ok` e os respetivos contraexemplos (`ce_base`, `ce_step`).
    * **`e_invariante(modelo, inv, prop=None)`:** verifica em blocos `with Solver(name="z3")` independentes as três obrigações de um invariante indutivo: iniciação ($\mathsf{I} \land \neg\mathsf{inv}$ insat), preservação ($\mathsf{inv}(\mathsf{X}_0) \land \mathsf{T}(\mathsf{X}_0, \mathsf{X}_1) \land \neg\mathsf{inv}(\mathsf{X}_1)$ insat) e, quando `prop` é fornecida, implicação da propriedade ($\mathsf{inv} \land \neg\mathsf{prop}$ insat). Se `prop` for omitida, `implica_prop` fica `None` para distinguir "não testado" de "validado".
    * **`cria_inv_seguranca(modelo)`:** devolve o predicado linear `inv(s)` usando `modelo["Gp"]` e as constantes exatas deduzidas para `P_BASE` ($I \in [0, 60]$, $G_p \in [78, 188]$ e a restrição temporal em `SUSP` com limiar $t = 40$, inclinação $1{,}2$ e teto $112$). Manter essas constantes fixas em `inv` é intencional, para que na Alínea 6 se possa testar diretamente o mesmo invariante com $L_s = 72$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes da $k$-indução e do invariante indutivo (Alínea 4)
    """)


@app.cell
def _(
    ALARME,
    P_BASE,
    cria_inv_seguranca,
    cria_modelo,
    e_invariante,
    imprime_traco,
    k_inducao,
    valida_traco,
):
    prop_G = lambda s: GE(s["G"], Real(70))
    prop_alarme = lambda s: Not(Equals(s["m"], ALARME))

    def testa_alinea4():
        M = cria_modelo(P_BASE)

        # 1. Falha da k-indução para G >= 70
        print("=== k-indução para G >= 70 ===")
        for k in (1, 2, 3):
            t0 = time.time()
            res = k_inducao(M, prop_G, k)
            dt = time.time() - t0
            assert res["base_ok"] and not res["step_ok"] and res["ce_step"] is not None
            tipos = valida_traco(M, res["ce_step"], init_fn=lambda s: TRUE())
            print(f"  k = {k}: base={res['base_ok']}, passo={res['step_ok']} [{dt:.3f} s]")
            if k == 1:
                print("\nContraexemplo de indução (k = 1):")
                imprime_traco(M, res["ce_step"], tipos)

        # 2. Validação do invariante indutivo para as duas propriedades
        inv = cria_inv_seguranca(M)
        print("\n=== Verificação do invariante indutivo (P_BASE) ===")
        for nome, prop in (
            ("G >= 70", prop_G),
            ("m != ALARME", prop_alarme),
        ):
            res_inv = e_invariante(M, inv, prop)
            assert (
                res_inv["valido"]
                and res_inv["iniciacao"]
                and res_inv["preservacao"]
                and res_inv["implica_prop"]
            ), (nome, res_inv)
            print(
                f"  {nome:<12} -> válido={res_inv['valido']} "
                f"(init={res_inv['iniciacao']}, step={res_inv['preservacao']}, "
                f"prop={res_inv['implica_prop']})  [OK]"
            )

        # 3. Testes negativos de e_invariante (rejeita invariantes inválidos)
        r_neg1 = e_invariante(M, prop_G, prop_G)
        assert not r_neg1["valido"] and r_neg1["iniciacao"] and not r_neg1["preservacao"]
        r_neg2 = e_invariante(M, lambda s: GE(s["G"], Real(150)), prop_G)
        assert not r_neg2["valido"] and not r_neg2["iniciacao"]
        print("  Testes negativos de e_invariante (G>=70 e G>=150 rejeitados)  [OK]")

    testa_alinea4()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    1. **Falha da $k$-indução para $G \ge 70$:** executa `k_inducao` sobre `P_BASE` para $k \in \{1, 2, 3\}$, confirmando que em todos os casos a base passa (`base_ok = True`), o passo indutivo falha (`step_ok = False`) e o contraexemplo `ce_step` respeita as transições do FOTS via `valida_traco(..., init_fn=lambda s: TRUE())`. Para $k = 1$, o Z3 devolve um passo inalcançável (os valores variam entre execuções; por exemplo, `(SUSP, G=70, I=5, t=0, r=0) → (SUSP, G=69, I=2.5, t=10)`, com $G_p = 68 < 78$). Todos estes contraexemplos violam algum limite do invariante da Alínea 4 (por exemplo, $G_p \ge 78$ ou $I \le 60$), mostrando que $G \ge 70$ não é indutiva por si só.
    2. **Validação do invariante indutivo (`e_invariante`):** verifica que `cria_inv_seguranca(M)` satisfaz simultaneamente a iniciação, a preservação e a implicação da propriedade (`valido = True`, `iniciacao = True`, `preservacao = True`, `implica_prop = True`) tanto para $G \ge 70$ como para `m != ALARME`, provando ambas as propriedades de segurança para qualquer número de passos com $L_s = 90$.
    3. **Testes negativos de `e_invariante`:** confirma que `G >= 70` falha na preservação (passando na iniciação) e que `G >= 150` falha logo na iniciação.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 5: Vivacidade Limitada Pós-Refeição

    ## Formulação como procura do traço mais longo
    A partir do estado pós-refeição (`BOLUS`, $G = 210$, $I = 0$, $t = 0$) e com entrada limitada
    a $r \in [0, 0{,}5]$ (`P_REFEICAO = {**P_BASE, "r_max": Fraction("0.5")}`), pretende-se saber
    durante quanto tempo, no **pior caso**, a glicose se mantém estritamente acima de $180$ mg/dL.

    Não se aplica `bmc` diretamente à propriedade $G > 180$, pois o BMC procura o traço mais
    *curto* que viola a propriedade (o que corresponderia ao melhor caso, $r = 0$). Em vez disso,
    procura-se o maior $k$ para o qual existe um traço válido que mantém $G > 180$ em todos os estados
    $0, \dots, k$:

    $$\Phi_k \;\equiv\; \mathsf{init\_refeicao}(\mathsf{X}_0) \;\land\; \bigwedge_{i=0}^{k-1} \mathsf{T}_{r \le 0{,}5}(\mathsf{X}_i, \mathsf{X}_{i+1}) \;\land\; \bigwedge_{i=0}^{k} (G_i > 180)$$

    Como $\Phi_{k+1}$ implica $\Phi_k$, o primeiro valor $k$ em que $\Phi_k$ é insatisfazível prova
    de forma exata que $k_{\max} = k - 1$ é o **máximo global**. Distinguem-se ainda o comprimento
    total $k_{\max}$ e o número de transições temporizadas (`temp`), pois cada par
    `BOLUS → BASAL → BOLUS` acrescenta duas transições discretas de duração nula.
    """)


@app.cell
def _(BOLUS, P_BASE, extrai_traco):
    P_REFEICAO = {**P_BASE, "r_max": Fraction("0.5")}

    def init_refeicao(s):
        """Estado pós-refeição: BOLUS, G = 210, I = 0, t = 0."""
        return And(
            Equals(s["m"], BOLUS),
            Equals(s["G"], Real(210)),
            Equals(s["I"], Real(0)),
            Equals(s["t"], Real(0)),
        )

    def prop_acima_180(s):
        """Condição de permanência acima do limiar pós-refeição: G > 180."""
        return GT(s["G"], Real(180))

    def traco_mais_longo(modelo, init_fn, prop, K_lim=30):
        """Procura incrementalmente o maior k <= K_lim com traço a partir de init_fn
        satisfazendo prop em todos os estados 0..k. Devolve (k_max, traco, provado),
        onde provado=True indica que k_max + 1 é insatisfazível (máximo global)."""
        declare = modelo["declare"]
        trans = modelo["trans"]

        with Solver(name="z3") as slv:
            estados = [declare(0)]
            slv.add_assertion(init_fn(estados[0]))
            slv.add_assertion(prop(estados[0]))

            if not slv.solve():
                return None, None, True

            k_max = 0
            traco_max = extrai_traco(slv.get_model(), estados)

            for k in range(1, K_lim + 1):
                estados.append(declare(k))
                slv.add_assertion(trans(estados[k - 1], estados[k]))
                slv.add_assertion(prop(estados[k]))

                if slv.solve():
                    k_max = k
                    traco_max = extrai_traco(slv.get_model(), estados)
                else:
                    return k_max, traco_max, True

            return k_max, traco_max, False

    return P_REFEICAO, init_refeicao, prop_acima_180, traco_mais_longo


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`P_REFEICAO`:** cria um novo dicionário a partir de `P_BASE` alterando apenas `r_max` para
      `Fraction("0.5")`, preservando `P_BASE` intacto para a Alínea 6.
    * **`init_refeicao(s)` e `prop_acima_180(s)`:** definem o estado inicial pós-refeição
      (`BOLUS`, $G = 210$, $I = 0$, $t = 0$) e a condição $G > 180$ exigida em todos os estados.
    * **`traco_mais_longo(modelo, init_fn, prop, K_lim=30)`:** mantém um único *solver* Z3
      incremental, acrescentando `trans(X_{k-1}, X_k)` e `prop(X_k)` a cada iteração. Enquanto for
      `sat`, atualiza `k_max` e o traço testemunha (via `extrai_traco`, em valores `Fraction` exatos);
      no primeiro `unsat`, devolve imediatamente `(k_max, traco_max, True)`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes da vivacidade limitada (Alínea 5)
    """)


@app.cell
def _(
    P_REFEICAO,
    cria_modelo,
    extrai_traco,
    imprime_traco,
    init_refeicao,
    prop_acima_180,
    traco_mais_longo,
    valida_traco,
):
    def _simula_direto(P, m0, G0, I0, t0, r_val, n_passos):
        """Simulação direta em Python puro (Fraction), independente do pySMT/Z3."""
        Delta = P["Delta"]
        a, b = P["a"], P["b"]
        u_b, u_B = P["u_b"], P["u_B"]
        L_s, T_B, T_S = P["L_s"], P["T_B"], P["T_S"]
        a_sobre_b = a / b

        est = {"m": m0, "G": Fraction(G0), "I": Fraction(I0), "t": Fraction(t0)}
        traco = [dict(est)]
        tipos = []
        for _ in range(n_passos):
            m, G, I, t = est["m"], est["G"], est["I"], est["t"]
            gp = G - a_sobre_b * I
            # 0: BASAL, 1: BOLUS, 2: SUSP, 3: ALARME
            if m == 3:
                tipos.append("disc")
            elif G < 50 or G > 300:
                est = {"m": 3, "G": G, "I": I, "t": t}
                tipos.append("disc")
            elif m == 0 and gp < L_s:
                est = {"m": 2, "G": G, "I": I, "t": Fraction(0)}
                tipos.append("disc")
            elif m == 0 and G > 180 and gp >= L_s:
                est = {"m": 1, "G": G, "I": I, "t": Fraction(0)}
                tipos.append("disc")
            elif m == 1 and gp < L_s:
                est = {"m": 2, "G": G, "I": I, "t": Fraction(0)}
                tipos.append("disc")
            elif m == 1 and (t >= T_B or G <= 140):
                est = {"m": 0, "G": G, "I": I, "t": t}
                tipos.append("disc")
            elif m == 2 and G > 100 and t >= T_S:
                est = {"m": 0, "G": G, "I": I, "t": t}
                tipos.append("disc")
            else:
                u = u_b if m == 0 else (u_B if m == 1 else Fraction(0))
                est = {
                    "m": m,
                    "G": G + Delta * (r_val - a * I),
                    "I": I + Delta * (u - b * I),
                    "t": t + Delta,
                }
                tipos.append("temp")
            traco.append(dict(est))
        return traco, tipos

    def testa_alinea5():
        M_ref = cria_modelo(P_REFEICAO)

        # 1. Procura exata do traço mais longo com G > 180 em todos os estados
        t0 = time.time()
        k_max, traco_max, provado = traco_mais_longo(
            M_ref, init_refeicao, prop_acima_180, K_lim=30
        )
        dt = time.time() - t0
        assert provado and k_max == 11, (k_max, provado)
        assert all(est["G"] > 180 for est in traco_max)

        tipos = valida_traco(M_ref, traco_max, init_fn=init_refeicao)
        n_temp = tipos.count("temp")
        n_disc = tipos.count("disc")
        delta_min = int(P_REFEICAO["Delta"])
        assert n_temp == 7 and n_disc == 4, (n_temp, n_disc)

        print(f"=== Traço mais longo com G > 180 (r <= 0.5) [{dt:.3f} s] ===")
        print(
            f"  k_max = {k_max} transições ({n_temp} temp, {n_disc} disc) | "
            f"provado = {provado} | tempo = {n_temp * delta_min} min"
        )
        imprime_traco(M_ref, traco_max, tipos)

        # 2. Pior caso exato (r = 0.5 em todos os passos temp) até k = 12 para mostrar o cruzamento
        with Solver(name="z3") as slv:
            st = [M_ref["declare"](i) for i in range(13)]
            slv.add_assertion(init_refeicao(st[0]))
            for i in range(12):
                slv.add_assertion(M_ref["trans"](st[i], st[i + 1]))
                slv.add_assertion(
                    Implies(
                        M_ref["trans_temp"](st[i], st[i + 1]),
                        Equals(st[i]["r"], Real(Fraction("0.5"))),
                    )
                )
            assert slv.solve(), "Traço com r = 0.5 devia ser satisfazível"
            traco_pior = extrai_traco(slv.get_model(), st)

        tipos_pior = valida_traco(M_ref, traco_pior, init_fn=init_refeicao)
        t11 = tipos_pior[:11].count("temp") * delta_min
        t12 = tipos_pior[:12].count("temp") * delta_min
        assert t11 == 70 and t12 == 80, (t11, t12)
        assert traco_pior[11]["G"] == Fraction(2957, 16)   # 184.8125
        assert traco_pior[12]["G"] == Fraction(5693, 32)   # 177.90625
        print(f"\n=== Evolução com r = 0.5 fixo até k = 12 (atinge G <= 180 em {t12} min) ===")
        imprime_traco(M_ref, traco_pior, tipos_pior)
        print(
            f"  i = 11 ({t11} min): G = {float(traco_pior[11]['G']):.4f} > 180 | "
            f"i = 12 ({t12} min): G = {float(traco_pior[12]['G']):.5f} <= 180  [OK]"
        )

        # 3. Verificação independente em Python puro (Fraction), sem pySMT/Z3
        sim_traco, sim_tipos = _simula_direto(
            P_REFEICAO, 1, 210, 0, 0, Fraction("0.5"), 12
        )
        assert sim_tipos == tipos_pior, (sim_tipos, tipos_pior)
        for i, (e_sim, e_z3) in enumerate(zip(sim_traco, traco_pior)):
            for chave in ("m", "G", "I", "t"):
                assert e_sim[chave] == e_z3[chave], (
                    f"Divergência em i={i}, {chave}: {e_sim[chave]} != {e_z3[chave]}"
                )
        sim_tempo_acima = max(
            sim_tipos[:i].count("temp") * delta_min
            for i, e in enumerate(sim_traco)
            if e["G"] > 180
        )
        assert sim_tempo_acima == t11
        print(
            "\n  Verificação independente (_simula_direto, Fraction): "
            "13 estados e 12 tipos idênticos ao FOTS  [OK]"
        )

    testa_alinea5()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    1. **Traço mais longo (`traco_mais_longo`):** com `P_REFEICAO` ($r \in [0, 0{,}5]$), $\Phi_k$ é
       satisfazível até $k = 11$ e insatisfazível em $k = 12$ (`provado = True`). O traço testemunha
       tem **12 estados** ($i = 0, \dots, 11$), **11 transições no total**, sendo **7 temporizadas**
       ($7 \times 10 = 70$ min) e **4 discretas** (os dois pares `BOLUS → BASAL → BOLUS` quando o
       relógio do modo atinge $t = 30$ min, aos $30$ e $60$ min globais, com *reset* $t := 0$ ao
       regressar a `BOLUS`). A função `valida_traco` confirma a validade e a urgência de cada passo;
       como $\Phi_{11}$ admite qualquer $r_i \le 0{,}5$ desde que $G_{11} > 180$, a testemunha
       devolvida pelo Z3 pode usar valores de $r_i$ inferiores a $0{,}5$.
    2. **Pior caso exato ($r = 0{,}5$ em todos os passos temporizados):** enquanto $G > 180$, vale
       sempre $G_p > 180 - 0{,}4 \cdot 60 = 156 > 90 = L_s$ (pois $I < 60$), pelo que qualquer passagem
       por `BASAL` regressa de imediato a `BOLUS` em tempo zero. Assim, em todos os traços de
       $\Phi_{11}$, todos os passos temporizados ocorrem em `BOLUS`, $I$ evolui independentemente de
       $r$ e $G$ cresce com $r$: fixar $r = 0{,}5$ maximiza a glicose em cada instante. Os valores
       exatos obtidos são $G_{11} = \frac{2957}{16} = 184{,}8125 > 180$ mg/dL aos $70$ min e
       $G_{12} = \frac{5693}{32} = 177{,}90625 \le 180$ mg/dL aos $80$ min (8.º passo temporizado).
       Como a discretização de Euler só observa os instantes múltiplos de $\Delta = 10$ min, conclui-se
       que no pior caso $G > 180$ se mantém até à leitura dos **70 min** (7 passos temporizados,
       11 transições no total), deixando de valer na leitura seguinte, aos **80 min**.
       Adicionalmente, `ALARME` não pode disparar enquanto $G > 180$: como $G_{p,0} = 210$ e,
       em `BOLUS` com $r \le 0{,}5$, vale $G_p' \le G_p - 7 \le 203 < 210$, mantêm-se $G_p \le 210$
       e $I < 60$ em todos os estados, pelo que $G = G_p + 0{,}4I < 234 < 300$.
    3. **Verificação independente (`_simula_direto`):** simula os mesmos 12 passos a partir de
       `(BOLUS, 210, 0, 0)` com $r = 0{,}5$ diretamente em Python puro com `Fraction`, sem usar
       `pySMT` nem `Z3`, e confirma coincidência exata nos 13 estados `(m, G, I, t)` e nos 12 tipos
       de transição (`disc`/`temp`). Como neste trajeto não ocorrem guardas sobrepostas, a simulação
       determinística coincide integralmente com `traco_pior` e valida de forma independente os
       tempos `t11` e `t12`, calculados a partir de `tipos_pior[:i].count("temp") * delta_min`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 6: Redução de $L_s$ para $72$ mg/dL e Condição Paramétrica

    ## Efeito de baixar $L_s$ para $72$ mg/dL
    Mantendo os restantes parâmetros de `P_BASE` e substituindo apenas $L_s$ por $72$ mg/dL
    (`P_72 = {**P_BASE, "L_s": Fraction("72")}`), o controlador deixa a glicose prevista $G_p$
    descer até $72$ mg/dL antes de suspender a infusão (`SUSP`). Como num único passo temporizado
    em `BASAL` ($u_b = 1$, $r = 0$) $G_p$ cai $\Delta \frac{a}{b} u_b = 10 \cdot 0{,}4 \cdot 1 = 4$
    mg/dL, o sistema atravessa $L_s$ para $G_p = 68 < 70$ mg/dL; já em `SUSP`, a insulina ativa
    tende para $0$ e arrasta $G$ para baixo de $70$ mg/dL.

    Em contrapartida, o modo `ALARME` ($G < 50 \lor G > 300$) permanece **inalcançável** mesmo com
    $L_s = 72$, pois após um passo temporizado em `BASAL` vale $G_p' \ge 72 - 4 = 68 \ge 50$, em `BOLUS` (onde $G > 140$ e
    $I \le 60$) vale $G_p > 140 - 24 = 116 \implies G_p' > 104$, em `SUSP` $G_p$ não decresce, e
    o limite superior $G_p \le 188$ continua a garantir $G \le 212 \le 300$.

    ## Relação entre $L_s$, $\Delta$, $a$, $b$ e $u_B$ que garante $G \ge 70$
    Da equação exata de evolução de $G_p$ num passo temporizado de Euler:

    $$G_p' = G_p + \Delta\left(r - \frac{a}{b}\,u\right)$$

    Como $r \ge 0$ e $u \le u_B$ em todos os modos (assumindo $0 \le u_b \le u_B$), a maior descida
    de $G_p$ num único passo a partir de um estado com $G_p \ge L_s$ é $\Delta \frac{a}{b} u_B$
    (atingida no pior caso em `BOLUS` com $r = 0$). Uma vez que $G_p < L_s$, a urgência impõe a
    entrada em `SUSP` ($u = 0$), onde $G_p' = G_p + \Delta r \ge G_p$ deixa de baixar. Assim, se
    inicialmente $G_{p,0} \ge L_s - \Delta \frac{a}{b} u_B$ e $\Delta b \le 1$ (para que $I \ge 0$
    se preserve), vale o invariante $G_p \ge L_s - \Delta \frac{a}{b} u_B$. Como $G = G_p + \frac{a}{b} I \ge G_p$,
    uma **condição suficiente** de segurança contra hipoglicemia é:

    $$L_s - \Delta\,\frac{a}{b}\,u_B \ge 70 \quad\Longleftrightarrow\quad L_s \ge 70 + \Delta\,\frac{a}{b}\,u_B$$

    Com os restantes parâmetros de `P_BASE` ($\Delta = 10$, $\frac{a}{b} = 0{,}4$, $u_B = 3$),
    obtém-se $\Delta \frac{a}{b} u_B = 12$ mg/dL, logo:

    $$L_s \ge 82\text{ mg/dL}$$

    * **Valor de referência ($L_s = 90$):** $90 - 12 = 78 \ge 70$ (seguro, com folga de $8$ mg/dL).
    * **Valor reduzido ($L_s = 72$):** $72 - 12 = 60 < 70$ (não satisfaz a condição; viola segurança).
    * **Observação (limite mais apertado):** a condição acima usa $u_B$ sem explorar a guarda de saída
        $G \le 140$ de `BOLUS`. Como em `BOLUS` vale $I \le u_B / b = 60$ e $G > 140$, na prática tem-se
        sempre $G_p > 116$ e $G_p' > 104 \ge 70$ — apenas `BASAL` ($u_b = 1$) chega perto de $L_s$. Usando
        $u_b$ em vez de $u_B$, obtém-se o limite mais apertado $L_s \ge 70 + \Delta \frac{a}{b} u_b = 74$
        mg/dL (válido desde que `BOLUS` não faça $G_p'$ descer abaixo de $70$, isto é,
        $140 - \frac{a}{b}\frac{u_B}{b} - \Delta\frac{a}{b}u_B = 104 \ge 70$), também confirmado nos
        testes abaixo (com $L_s = 74$ válido e $L_s = 73$ já inseguro).
    """)


@app.cell
def _(BASAL, BOLUS, SUSP):
    def cria_inv_parametrico(modelo, gp_min):
        """Versão parametrizada do invariante da Alínea 4 para testar outros valores de L_s.
        Usa os parâmetros de modelo['P'], impõe G_p >= gp_min e assume
        L_s + r_max * (T_S + Delta) <= gp_max (i.e., L_s <= 140 com os restantes valores de P_BASE)."""
        P = modelo["P"]
        a_b = P["a"] / P["b"]
        I_max = P["u_B"] / P["b"]
        t_lim = P["T_S"] + P["Delta"]
        gp_max = Fraction(180) + P["Delta"] * (P["r_max"] - a_b * P["u_b"])
        gp_susp_teto = Fraction(100) + P["Delta"] * P["r_max"]
        Gp = modelo["Gp"]

        def inv(s):
            m, I, t = s["m"], s["I"], s["t"]
            gp = Gp(s)
            return And(
                Or(Equals(m, BASAL), Equals(m, BOLUS), Equals(m, SUSP)),
                GE(t, Real(0)),
                GE(I, Real(0)),
                LE(I, Real(I_max)),
                GE(gp, Real(gp_min)),
                LE(gp, Real(gp_max)),
                Implies(
                    Equals(m, SUSP),
                    And(
                        Implies(
                            LT(t, Real(t_lim)),
                            LE(gp, Plus(Real(P["L_s"]), Times(Real(P["r_max"]), t))),
                        ),
                        Implies(GE(t, Real(t_lim)), LE(gp, Real(gp_susp_teto))),
                    ),
                ),
            )

        return inv

    return (cria_inv_parametrico,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`cria_inv_parametrico(modelo, gp_min)`:** mantém a mesma estrutura linear do invariante
      de `cria_inv_seguranca`, mas deriva automaticamente os restantes limites em `Fraction` exatos
      a partir de `modelo["P"]` ($I_{\max} = u_B / b$, $t_{\lim} = T_S + \Delta$, teto em `SUSP`
      $100 + \Delta r_{\max}$ e $G_{p,\max} = 180 + \Delta(r_{\max} - \frac{a}{b} u_b)$) e usa
      `P["L_s"]` na reta de `SUSP`. Isto permite provar tanto a segurança de `m != ALARME` para
      $L_s = 72$ (com `gp_min = 68`) como a validade completa dos limiares $L_s = 82$ e $L_s = 74$
      (com `gp_min = 70`), sem alterar o invariante fixo `cria_inv_seguranca` da Alínea 4.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes com $L_s = 72$ e validação paramétrica (Alínea 6)
    """)


@app.cell
def _(
    ALARME,
    P_BASE,
    bmc,
    cria_inv_parametrico,
    cria_inv_seguranca,
    cria_modelo,
    e_invariante,
    imprime_traco,
    valida_traco,
):
    def testa_alinea6():
        prop_G = lambda s: GE(s["G"], Real(70))
        prop_alarme = lambda s: Not(Equals(s["m"], ALARME))
        delta_min = int(P_BASE["Delta"])

        # 1. BMC com L_s = 72: contraexemplo válido para G >= 70
        P_72 = {**P_BASE, "L_s": Fraction("72")}
        M72 = cria_modelo(P_72)
        t0 = time.time()
        res_72 = bmc(M72, prop_G, 20)
        dt = time.time() - t0
        assert res_72 is not None, "Esperava-se contraexemplo para G >= 70 com L_s = 72"
        k_72, traco_72 = res_72
        tipos_72 = valida_traco(M72, traco_72)
        assert k_72 == 10, k_72
        assert tipos_72 in (
            ["temp"] * 6 + ["disc"] + ["temp"] * 3,
            ["temp"] * 7 + ["disc"] + ["temp"] * 2,
        ), tipos_72
        assert traco_72[-1]["G"] < 70
        assert all(est["G"] >= 70 for est in traco_72[:-1])
        tempo_72 = tipos_72.count("temp") * delta_min

        print(
            f"=== BMC com L_s = 72: violação de G >= 70 em k = {k_72} "
            f"({tempo_72} min) [{dt:.3f} s] ==="
        )
        imprime_traco(M72, traco_72, tipos_72)
        print(
            f"  G final exato = {traco_72[-1]['G']} "
            f"(≈ {float(traco_72[-1]['G']):.4f} < 70)  [OK]"
        )

        # 2. ALARME continua inalcançável com L_s = 72 (BMC até K=20 e invariante com G_p >= 68)
        assert bmc(M72, prop_alarme, 20) is None
        inv_al_72 = cria_inv_parametrico(M72, gp_min=Fraction("68"))
        res_al_72 = e_invariante(M72, inv_al_72, prop_alarme)
        assert (
            res_al_72["valido"]
            and res_al_72["iniciacao"]
            and res_al_72["preservacao"]
            and res_al_72["implica_prop"]
        ), res_al_72
        print("\n=== Alarme com L_s = 72 ===")
        print("  BMC (K=20) -> None | e_invariante (G_p >= 68) -> válido=True  [OK]")

        # 3. Falha do invariante da Alínea 4 (cria_inv_seguranca) quando L_s = 72
        inv_90 = cria_inv_seguranca(M72)
        res_inv_72 = e_invariante(M72, inv_90, prop_G)
        assert (
            not res_inv_72["valido"]
            and res_inv_72["iniciacao"]
            and not res_inv_72["preservacao"]
            and res_inv_72["implica_prop"]
        ), res_inv_72
        print("\n=== Invariante da Alínea 4 testado com L_s = 72 ===")
        print(
            f"  válido={res_inv_72['valido']} (init={res_inv_72['iniciacao']}, "
            f"step={res_inv_72['preservacao']}, prop={res_inv_72['implica_prop']})"
        )
        imprime_traco(M72, res_inv_72["ce_preservacao"])
        ce_p = res_inv_72["ce_preservacao"]
        a_b = M72["consts"]["a_sobre_b_frac"]
        gp0 = ce_p[0]["G"] - a_b * ce_p[0]["I"]
        gp1 = ce_p[1]["G"] - a_b * ce_p[1]["I"]
        print(f"  G_p exato: {gp0} (≈ {float(gp0):.6f}) -> {gp1} (≈ {float(gp1):.6f} < 78)")

        # 4. Validação dos limiares paramétricos: L_s = 82 (u_B), L_s = 74 (u_b) e L_s = 73 (falha)
        print("\n=== Validação dos limiares paramétricos ===")
        for ls_val, rotulo in (
            (Fraction("82"), "condição geral com u_B (70 + Δ·(a/b)·u_B)"),
            (Fraction("74"), "limite apertado com u_b (70 + Δ·(a/b)·u_b)"),
        ):
            M_ls = cria_modelo({**P_BASE, "L_s": ls_val})
            inv_ls = cria_inv_parametrico(M_ls, gp_min=Fraction("70"))
            for nome_p, prop in (("G >= 70", prop_G), ("m != ALARME", prop_alarme)):
                r_ls = e_invariante(M_ls, inv_ls, prop)
                assert r_ls["valido"], (ls_val, nome_p, r_ls)
            print(f"  L_s = {ls_val} ({rotulo}): ambas provadas  [OK]")

        M73 = cria_modelo({**P_BASE, "L_s": Fraction("73")})
        res_73 = bmc(M73, prop_G, 20)
        assert res_73 is not None, "Esperava-se violação com L_s = 73"
        k_73, traco_73 = res_73
        valida_traco(M73, traco_73)
        assert traco_73[-1]["G"] < 70
        print(
            f"  L_s = 73 (abaixo de 74): violação em k = {k_73}, "
            f"G final = {float(traco_73[-1]['G']):.6f} < 70  [OK]"
        )

    testa_alinea6()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    1. **Contraexemplo com $L_s = 72$ (`bmc`):** encontra uma violação mínima de $G \ge 70$ em
       **`k = 10` transições** (9 passos temporizados, ou **90 min**, e 1 transição discreta),
       em um de dois padrões equivalentes em comprimento: **6 passos em `BASAL` + `BASAL → SUSP` +
       3 em `SUSP`** (por exemplo, $G_0 = 100, I_0 = 20, r = 0 \implies G_9 = 70$ e $G_{10} = 69$)
       ou **7 passos em `BASAL` + `BASAL → SUSP` + 2 em `SUSP`** (por exemplo,
       $G_0 = 100, I_0 = 10, r = 0 \implies G_{10} = \frac{8959}{128} \approx 69{,}9922$). Em
       ambos os casos, o salto `BASAL → SUSP` (com *reset* $t := 0$) ocorre assim que $G_p$ cai
       abaixo de $72$ (com descida máxima de $4$ mg/dL por passo em `BASAL`) e, já em `SUSP`, a
       insulina acumulada ainda baixa $G$ abaixo de $70$. Como o Z3 pode escolher qualquer um destes
       traços ou valores de $r_i$ ligeiramente positivos, `G` final é impresso em `Fraction` e com
       4 casas decimais. `valida_traco` confirma todas as transições e a urgência.
    2. **`ALARME` com $L_s = 72$:** `bmc` devolve `None` até $K = 20$ e `e_invariante` com
       `cria_inv_parametrico(M72, gp_min=68)` prova `m != ALARME` para qualquer número de passos.
    3. **Falha do invariante da Alínea 4:** `cria_inv_seguranca` continua a passar na iniciação e
       a implicar $G \ge 70$, mas falha na **preservação** (`step=False`), pois em `BASAL` um
       estado com $78 \le G_p < 82$ permite um passo temporizado que leva $G_p'$ para baixo de $78$.
    4. **Validação dos limiares paramétricos:** confirma por `e_invariante` que tanto o limite
       geral $L_s = 82 = 70 + \Delta\frac{a}{b}u_B$ como o limite apertado
       $L_s = 74 = 70 + \Delta\frac{a}{b}u_b$ provam ambas as propriedades para qualquer número de
       passos, enquanto $L_s = 73$ já admite um contraexemplo válido (aqui o valor final de `G` é
       impresso com 6 casas decimais porque pode ficar muito próximo de `70`, como `69.999023`, que
       pode arredondar para `70.00` na tabela de `imprime_traco`).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Extensões Opcionais (Bónus)

    ## Bónus 1: Período de amostragem ($\Delta$)
    Mantendo os restantes parâmetros de `P_BASE`, a condição suficiente conservadora da Alínea 6
    ($L_s \ge 70 + \Delta \frac{a}{b} u_B$) impõe:

    $$90 \ge 70 + 1{,}2\,\Delta \quad\Longleftrightarrow\quad \Delta \le \frac{50}{3} \approx 16{,}67\text{ min}$$

    No entanto, explorando a guarda de saída $G \le 140$ de `BOLUS` (onde $I \le 60 \implies G_p > 116$):
    * Em `BASAL`, $G_p \ge 90 \implies G_p' \ge 90 - 0{,}4\Delta \ge 70 \iff \Delta \le 50$ min.
    * Em `BOLUS`, $G_p' > 116 - 1{,}2\Delta \ge 70 \iff \Delta \le \frac{115}{3} \approx 38{,}33$ min.
    * Para preservar $I \ge 0$ no passo de Euler $I' = (1 - b\Delta)I + \Delta u$ (com $b = 0{,}05$/min),
      exige-se $1 - b\Delta \ge 0 \iff \Delta \le \frac{1}{b} = 20$ min.

    Assim, o **maior $\Delta$ simultaneamente seguro e fisicamente válido** na aproximação de Euler
    é **$\Delta = 20$ min** (onde em `BOLUS` vale $G_p' > 116 - 24 = 92 \ge 70$, em `BASAL` vale
    $G_p' \ge 90 - 8 = 82 \ge 70$ e $G \le 196 + 24 = 220 \le 300$). Para $\Delta > 20$, o fator
    $1 - b\Delta$ torna-se negativo e `SUSP` passa a produzir insulina ativa negativa ($I' < 0$),
    um artefacto numérico não físico que acaba por causar até a violação de $G \ge 70$ para passos
    maiores.
    """)


@app.cell
def _(
    ALARME,
    P_BASE,
    bmc,
    cria_inv_parametrico,
    cria_modelo,
    e_invariante,
    imprime_traco,
    valida_traco,
):
    def testa_bonus_delta():
        prop_G = lambda s: GE(s["G"], Real(70))
        prop_alarme = lambda s: Not(Equals(s["m"], ALARME))
        prop_I_pos = lambda s: GE(s["I"], Real(0))

        # 1. Limite conservador (16, 50/3) e limite de positividade de Euler (20)
        print("=== Bónus 1: Sensibilidade ao período de amostragem (Δ) ===")
        for delta, rotulo in (
            (Fraction("16"), "abaixo do limite conservador 50/3"),
            (Fraction(50, 3), "limite conservador exato: 70 + Δ·(a/b)·u_B = 90"),
            (Fraction("20"), "limite de positividade de Euler: Δ = 1/b"),
        ):
            M_d = cria_modelo({**P_BASE, "Delta": delta})
            inv_d = cria_inv_parametrico(M_d, gp_min=Fraction("70"))
            for nome_p, prop in (
                ("G >= 70", prop_G),
                ("m != ALARME", prop_alarme),
                ("I >= 0", prop_I_pos),
            ):
                res = e_invariante(M_d, inv_d, prop)
                assert res["valido"], (delta, nome_p, res)
            print(
                f"  Δ = {str(delta):<5} ({float(delta):>5.2f} min) [{rotulo}]: "
                "G>=70, m!=ALARME e I>=0 provados  [OK]"
            )

        # 2. Δ = 21 (> 1/b = 20): Euler deixa de preservar I >= 0 em SUSP
        M_21 = cria_modelo({**P_BASE, "Delta": Fraction("21")})
        inv_21 = cria_inv_parametrico(M_21, gp_min=Fraction("70"))
        res_inv_21 = e_invariante(M_21, inv_21, prop_G)
        assert (
            not res_inv_21["valido"]
            and res_inv_21["iniciacao"]
            and not res_inv_21["preservacao"]
        ), res_inv_21
        res_I21 = bmc(M_21, prop_I_pos, 10)
        assert res_I21 is not None, "Esperava-se violação de I >= 0 com Δ = 21"
        k_21, traco_21 = res_I21
        tipos_21 = valida_traco(M_21, traco_21)
        assert k_21 == 3 and tipos_21 == ["temp", "disc", "temp"], (k_21, tipos_21)
        assert traco_21[-1]["I"] < 0
        print(f"\n=== Δ = 21 min: Euler perde positividade (I < 0 em k = {k_21}) ===")
        print(
            f"  e_invariante -> válido={res_inv_21['valido']} "
            f"(init={res_inv_21['iniciacao']}, step={res_inv_21['preservacao']})"
        )
        imprime_traco(M_21, traco_21, tipos_21)
        print(f"  I final exato = {traco_21[-1]['I']} (< 0, não físico)  [OK]")

        # 3. Com Δ = 40, até G >= 70 falha (através de um estado com I < 0)
        M_40 = cria_modelo({**P_BASE, "Delta": Fraction("40")})
        res_G40 = bmc(M_40, prop_G, 10)
        assert res_G40 is not None, "Esperava-se violação de G >= 70 com Δ = 40"
        k_40, traco_40 = res_G40
        tipos_40 = valida_traco(M_40, traco_40)
        assert traco_40[-1]["G"] < 70 and traco_40[-1]["I"] < 0
        print(f"\n=== Δ = 40 min: violação de G >= 70 em k = {k_40} (com I < 0) ===")
        imprime_traco(M_40, traco_40, tipos_40)
        print(
            f"  G final = {float(traco_40[-1]['G']):.2f} < 70, "
            f"I final = {float(traco_40[-1]['I']):.2f} < 0  [OK]"
        )

    testa_bonus_delta()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes (Bónus 1)
    1. **Validação até $\Delta = 20$ min:** `cria_inv_parametrico(..., gp_min=70)` prova $G \ge 70$,
       `m != ALARME` e $I \ge 0$ tanto em $\Delta = 16$ e no limite conservador exato $\Delta = 50/3$
       como em $\Delta = 20 = 1/b$ (onde `1 - b·Δ = 0`).
    2. **Quebra da validade física em $\Delta = 21$ min:** o invariante falha na preservação e `bmc`
       encontra `I < 0` logo em `k = 3` (`temp` em `BASAL` → `disc` para `SUSP` → `temp` em `SUSP`).
    3. **Violação de $G \ge 70$ em $\Delta = 40$ min:** confirma que, para passos grandes acima de
       $20$ min, a própria segurança glicémica é violada (por um traço não físico com $I < 0$).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    ## Bónus 2: Controlador ingénuo ($G$ em vez de $G_p$ nas guardas de suspensão)
    Substituindo `g_basal_susp` e `g_bolus_susp` por $G < L_s$ (alterando apenas as guardas de
    suspensão com `usa_gp=False` em `cria_modelo`, sem mudar o comportamento das Alíneas 2–6),
    o controlador deixa de descontar o efeito retardado $\frac{a}{b}\,I$ da insulina já presente
    no organismo. Em regime estacionário de `BASAL`, a insulina tende para $u_b/b = 20$ U, o que
    equivale a um atraso efetivo de $\frac{a}{b}\frac{u_b}{b} = 0{,}4 \cdot 20 = 8$ mg/dL no
    limiar de suspensão e dá o limite estacionário:

    $$L_s \ge 70 + \Delta\,\frac{a}{b}\,u_b + \frac{a}{b}\,\frac{u_b}{b} = 70 + 4 + 8 = 82\text{ mg/dL}$$

    *(Nota: após uma passagem por `BOLUS`, a insulina aproxima-se de $20$ U por cima, pelo que $82$
    mg/dL é apenas o limite em regime estacionário de `BASAL`, não uma condição global estritamente
    suficiente quando há `BOLUS`.)*

    * **Porque é que com $L_s = 90$ ainda não falha:** $L_s = 90$ tem folga acima dos $82$ mg/dL
      estacionários, e quem sai de `BOLUS` ($G > 140$, $I \le 60$) ainda percorre vários passos em
      `BASAL` antes de $G$ descer até $90$, dando tempo para $I$ decair até $I \le 20{,}625$ U
      (atingido ao fim de 6 passos em `BASAL` a partir de $I = 60$). Assim, `cria_inv_ingenuo_90`
      prova que `m != ALARME` e $G \ge 77 \ge 70$ ainda valem em `P_BASE`.
    * **Porque é que o controlador ingénuo é inseguro:** para limiares mais baixos onde o controlador
      com $G_p$ continua provadamente seguro (como **$L_s = 74$**, e mesmo **$L_s = 80$**), suspender
      apenas quando $G < L_s$ deixa insulina residual suficiente para empurrar $G$ abaixo de $70$
      depois de entrar em `SUSP`.
    """)


@app.cell
def _(
    ALARME,
    BASAL,
    BOLUS,
    P_BASE,
    SUSP,
    bmc,
    cria_inv_parametrico,
    cria_modelo,
    e_invariante,
    imprime_traco,
    valida_traco,
):
    def cria_inv_ingenuo_90(modelo):
        """Invariante indutivo do controlador ingénuo para P_BASE (L_s = 90)."""
        Gp = modelo["Gp"]

        def inv(s):
            m, I, t = s["m"], s["I"], s["t"]
            gp = Gp(s)
            return And(
                Or(Equals(m, BASAL), Equals(m, BOLUS), Equals(m, SUSP)),
                GE(t, Real(0)),
                GE(I, Real(0)),
                LE(I, Real(60)),
                GE(gp, Real(77)),
                LE(gp, Real(188)),
                Implies(Equals(m, BOLUS), GE(gp, Real(104))),
                Implies(
                    Equals(m, BASAL),
                    And(
                        Implies(GT(I, Real(40)), GE(gp, Real(104))),
                        Implies(GT(I, Real(30)), GE(gp, Real(100))),
                        Implies(GT(I, Real(25)), GE(gp, Real(96))),
                        Implies(GT(I, Real(Fraction("22.5"))), GE(gp, Real(92))),
                        Implies(GT(I, Real(Fraction("21.25"))), GE(gp, Real(88))),
                        Implies(GT(I, Real(Fraction("20.625"))), GE(gp, Real(84))),
                    ),
                ),
                Implies(
                    Equals(m, SUSP),
                    And(
                        LE(I, Real(Fraction("20.625"))),
                        Implies(
                            LT(t, Real(40)),
                            LE(gp, Plus(Real(90), Times(Real(Fraction("1.2")), t))),
                        ),
                        Implies(GE(t, Real(40)), LE(gp, Real(112))),
                    ),
                ),
            )

        return inv

    def testa_bonus_ingenuo():
        prop_G = lambda s: GE(s["G"], Real(70))
        prop_alarme = lambda s: Not(Equals(s["m"], ALARME))
        delta_min = int(P_BASE["Delta"])

        print("=== Bónus 2: Controlador ingénuo (G em vez de G_p na suspensão) ===")

        # 1. Com P_BASE (L_s = 90), o controlador ingénuo ainda é seguro
        M_ing_90 = cria_modelo(P_BASE, usa_gp=False)
        assert bmc(M_ing_90, prop_G, 20) is None
        inv_90 = cria_inv_ingenuo_90(M_ing_90)
        for nome_p, prop in (("G >= 70", prop_G), ("m != ALARME", prop_alarme)):
            res = e_invariante(M_ing_90, inv_90, prop)
            assert res["valido"], (nome_p, res)
        print(
            "  P_BASE (L_s = 90): BMC (K=20) -> None | "
            "e_invariante (G_p >= 77) -> válido=True  [OK]"
        )

        # 2. Comparação direta em L_s = 80 e L_s = 74 (G_p seguro vs. ingénuo inseguro)
        cenarios = (
            ("L_s = 80", Fraction("80"), 10, ["temp"] * 6 + ["disc"] + ["temp"] * 3),
            ("L_s = 74", Fraction("74"), 9, ["temp"] * 7 + ["disc"] + ["temp"]),
        )
        for rotulo, ls_val, k_esp, tipos_esp in cenarios:
            P_cen = {**P_BASE, "L_s": ls_val}
            M_gp = cria_modelo(P_cen, usa_gp=True)
            inv_gp = cria_inv_parametrico(M_gp, gp_min=Fraction("70"))
            assert e_invariante(M_gp, inv_gp, prop_G)["valido"]
            assert e_invariante(M_gp, inv_gp, prop_alarme)["valido"]

            M_ing = cria_modelo(P_cen, usa_gp=False)
            t0 = time.time()
            res_ing = bmc(M_ing, prop_G, 20)
            dt = time.time() - t0
            assert res_ing is not None, f"Esperava-se violação ingénua em {rotulo}"
            k_i, traco_i = res_ing
            tipos_i = valida_traco(M_ing, traco_i)
            assert k_i == k_esp and tipos_i == tipos_esp, (k_i, tipos_i)
            assert traco_i[-1]["G"] < 70
            n_temp = tipos_i.count("temp")

            print(
                f"\n=== {rotulo}: G_p seguro | ingénuo viola G >= 70 em k = {k_i} "
                f"({n_temp * delta_min} min) [{dt:.3f} s] ==="
            )
            imprime_traco(M_ing, traco_i, tipos_i)
            print(
                f"  G final exato = {traco_i[-1]['G']} "
                f"(≈ {float(traco_i[-1]['G']):.4f} < 70)  [OK]"
            )

    testa_bonus_ingenuo()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes (Bónus 2)
    1. **Em `P_BASE` ($L_s = 90$):** `bmc` devolve `None` até $K = 20$ e `cria_inv_ingenuo_90`
       prova $G \ge 70$ (via $G_p \ge 77$) e `m != ALARME` para qualquer número de passos.
    2. **Em $L_s = 80$:** o controlador com $G_p$ (`usa_gp=True`) mantém ambas as propriedades
       provadas por `e_invariante`, enquanto o ingénuo (`usa_gp=False`) viola $G \ge 70$ em
       **`k = 10`** (`6` passos em `BASAL`, salto para `SUSP` e `3` em `SUSP`, `90 min`).
    3. **Em $L_s = 74$:** o controlador com $G_p$ continua provadamente seguro para ambas as
       propriedades, enquanto o ingénuo viola $G \ge 70$ logo em **`k = 9`** (`7` passos em
       `BASAL`, salto para `SUSP` e `1` em `SUSP`, `80 min`).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    ## Bónus 3: Hiperglicemia persistente ($r_{\max} > \frac{a}{b}\,u_B$)
    Da evolução da glicose prevista em `BOLUS` ($u = u_B = 3$),

    $$G_p' = G_p + \Delta\left(r - \frac{a}{b}\,u_B\right)$$

    o limiar crítico é $\frac{a}{b}\,u_B = 0{,}4 \cdot 3 = 1{,}2$ mg/dL/min, exatamente o valor de
    $r_{\max}$ em `P_BASE` (por isso, em `P_BASE`, `BOLUS` garante $G_p' \le G_p \le 188$ e
    $G \le 212 \le 300$).

    Quando $r_{\max} > 1{,}2$, escrevendo $r_{\max} = 1{,}2 + \varepsilon$ ($\varepsilon > 0$),
    escolher $r = r_{\max}$ em `BOLUS` faz $G_p$ crescer um passo positivo constante
    $10\varepsilon > 0$ em cada leitura (as passagens `BOLUS → BASAL → BOLUS` ao atingir $t = T_B$
    são instantâneas e não reduzem $G_p$). Como $G \ge G_p$ (pois $I \ge 0$), $G$ acaba
    inevitavelmente por ultrapassar $300$ mg/dL e acionar `ALARME`. Para um excesso muito pequeno
    (como $r_{\max} = 1{,}3$), o desvio é apenas $+1$ mg/dL por passo e exigiria dezenas de transições
    no BMC; por isso testa-se `r_max = 2.5`, onde a saturação dispara `ALARME` em **`k = 11`
    transições** (70 min).

    **Significado clínico:** $\frac{a}{b}\,u_B$ representa a capacidade máxima de compensação da
    bomba. Uma entrada sustentada acima desse valor (refeições muito ricas em hidratos de carbono,
    stress/infeção com forte produção hepática ou limite de débito da bomba subdimensionado) satura
    a infusão em `BOLUS`, originando hiperglicemia progressiva fora do controlo automático — situação
    de risco agudo (ex.: cetoacidose diabética ou estado hiperosmolar) que exige intervenção manual
    sinalizada pelo modo `ALARME`.
    """)


@app.cell
def _(ALARME, P_BASE, bmc, cria_modelo, imprime_traco, valida_traco):
    def testa_bonus_hiper():
        prop_alarme = lambda s: Not(Equals(s["m"], ALARME))
        delta_min = int(P_BASE["Delta"])

        # Limiar crítico: (a / b) * u_B = 0.4 * 3 = 1.2 mg/dL/min
        limiar_r = (P_BASE["a"] / P_BASE["b"]) * P_BASE["u_B"]
        assert limiar_r == P_BASE["r_max"] == Fraction("1.2")

        print(
            f"=== Bónus 3: Hiperglicemia persistente (r_max > (a/b)·u_B = {float(limiar_r):.1f}) ==="
        )
        # Com r_max = 2.5 (> 1.2), ALARME por hiperglicemia (G > 300) é atingido em k = 11
        P_hiper = {**P_BASE, "r_max": Fraction("2.5")}
        M_hiper = cria_modelo(P_hiper)
        t0 = time.time()
        res_h = bmc(M_hiper, prop_alarme, 20)
        dt = time.time() - t0
        assert res_h is not None, "Esperava-se entrada em ALARME com r_max = 2.5"
        k_h, traco_h = res_h
        tipos_h = valida_traco(M_hiper, traco_h)
        n_temp = tipos_h.count("temp")
        assert k_h == 11 and n_temp == 7, (k_h, tipos_h)
        assert traco_h[-1]["m"] == 3 and traco_h[-2]["G"] > 300

        print(
            f"  r_max = 2.5: ALARME atingido em k = {k_h} transições "
            f"({n_temp} temp = {n_temp * delta_min} min) [{dt:.3f} s]"
        )
        imprime_traco(M_hiper, traco_h, tipos_h)
        print(
            f"  G antes de ALARME = {traco_h[-2]['G']} "
            f"(≈ {float(traco_h[-2]['G']):.4f} > 300)  [OK]"
        )

    testa_bonus_hiper()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes (Bónus 3)
    Confirma que `P_BASE` está exatamente no limite crítico $\frac{a}{b}\,u_B = 1{,}2$ mg/dL/min e
    que, ao subir `r_max` para `2.5`, o `bmc` devolve um contraexemplo válido (verificado por
    `valida_traco`) que atinge `ALARME` por hiperglicemia ($G > 300$, e não por $G < 50$) em
    **`k = 11` transições** (7 passos temporizados, ou 70 min, e 4 discretos: `BASAL → BOLUS`, o par
    `BOLUS → BASAL → BOLUS` em $t = 30$ min e `BOLUS → ALARME`).
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Registo de Utilização de LLM

    * **Claude:** usado para estruturar a resolução por fases, resolver erros simples, maioritariamente de sintaxe, durante a resolução do exercício e para ajudar na explicação tanto do código como dos testes de cada alínea.
    * **Gemini:** usado após a resolução de cada alínea para validar os resultados e/ou completar com alguma função que estivesse em falta, rever a análise escrita, corrigir pequenos detalhes e estruturar os testes para as várias alíneas.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Links:
    * **Claude:** https://claude.ai/share/0af905c4-8d1c-403d-8cd8-9c7a07c0cbd7
    * **Gemini:** https://share.gemini.google/8PhptuyVN5bp
    """)


if __name__ == "__main__":
    app.run()

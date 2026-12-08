# /// script
# dependencies = ["marimo", "z3-solver"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import math
    import time
    import marimo as mo
    import z3


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Resumo do Exercício 2: Raiz quadrada inteira com CHCs

    ## Contexto & Visão Geral
    O programa calcula $\lfloor\sqrt{n}\rfloor$ usando apenas somas, porque os quadrados perfeitos
    $1,4,9,16,\dots$ se obtêm somando os ímpares consecutivos $1,3,5,7,\dots$

    ```python
    INPUT  n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    assert r^2 <= n < (r+1)^2
    ```

    A variável $n$ é o *input* de que se calcula a raiz. As variáveis são inteiros **sem sinal de $w$ bits** ($w$ par),
    isto é, valores em $[0, 2^w-1]$. O **estado de erro** é o *overflow* na soma $s+t$, quando o resultado excede $2^w-1$.
    O objetivo é modelar o programa como um **CFA** e verificá-lo com **CHCs** (*Constrained Horn Clauses*)
    resolvidas pelo **Spacer** do Z3.

    ---

    ## Propriedades a verificar
    * **Correção parcial:** se o programa termina sem erro, `r` satisfaz a pós-condição.
    * **Segurança:** o erro de *overflow* nunca ocorre. Depende do limite $B$ imposto aos *inputs*:
      com $B$ demasiado grande, `s` ultrapassa a capacidade das variáveis antes de o ciclo terminar.
    * **Terminação:** o ciclo termina sempre.

    ---

    ## Objetivos Principais
    1. **Alínea 1, o CFA:** locais, guardas, relações de transição $\mathsf{T}_\ell$, o transformador
       $\mathsf{wp}_\ell$ de cada local, e os locais `error` e `stop`.
    2. **Alínea 2, as CHCs:** os sistemas orientado às pré-condições ($P_\ell$) e às pós-condições ($Q_\ell$),
       resolvidos com o Spacer em `BitVec` (com $w$ pequeno) e em `Int`, documentando os limites encontrados.
    3. **Alínea 3, o limite de segurança:** determinar $B_{\max}(w)$ e provar que o programa é seguro
       com $B_{\max}$ e inseguro com $B_{\max}+1$.
    4. **Alínea 4, a terminação:** função de *ranking* verificada com CHCs ou *look-aheads*.

    ---

    ## Decisões de interpretação
    * **Biblioteca:** usa-se o `z3` diretamente, e não o `pysmt`, porque é o `z3` que expõe o Spacer
      (`SolverFor("HORN")`). Os módulos `z3`, `math` e `time` são importados uma só vez, no bloco de *setup*.
    * **Um CFA para tudo:** uma única classe `CFA(w, B, tipo)`, parametrizada por $w$, $B$ e pelo tipo das variáveis
      (`BitVec` ou `Int`), serve as alíneas 2, 3 e 4. O estado é $\mathsf{X}=(n,r,s,t)$.
    * **Locais do CFA:** seis locais, `system`, `do` (o teste `while s <= n`), `corpo1`, `corpo2`, `stop` e `error`.
      Em `system`, $n$ sofre `havoc` e $r,s,t$ recebem $(0,1,1)$. O `assume 0 <= n < B` fica na guarda do ramo
      `system → do`.
    * **Ordem das atribuições:** no corpo do ciclo, `s = s + t` usa o `t` **já atualizado**. O corpo tem dois locais
      (`corpo1` para `r, t = r + 1, t + 2` e `corpo2` para `s = s + t`), um por linha, o que garante essa ordem.
      As CHCs respeitam-na.
    * **Overflow em `BitVec`:** usam-se **bits a mais**. As variáveis têm $w+2$ bits e o *overflow* é o teste explícito
      $s+t>2^w-1$. Nos estados acessíveis, $t+2\le 2^w+1$ e $s+t\le 2^{w+1}$, valores que cabem em $w+2$ bits, por isso
      nenhuma soma dá a volta antes de o teste a detetar. Os quadrados de $\varphi$ ($r^2$ e $(r+1)^2$) são calculados
      em $2(w+2)+1$ bits com `ZeroExt`. Preferiu-se isto a `BVAddNoOverflow` em $w$ bits, porque aí também $r+1$ e $t+2$
      teriam de ser vigiados, e os quadrados exigiriam na mesma estender os bits.
    * **Overflow em `Int`:** o erro é a condição explícita $s+t>2^w-1$, na guarda do ramo `corpo2 → error`.
    * **Pós-condição em `stop`:** o local `stop` leva a pós-condição do programa $\varphi\equiv r^2\le n<(r+1)^2$, e
      `error` é inacessível. Nas CHCs isto traduz-se em $\neg\varphi\land P_{\mathsf{stop}}\to\mathsf{False}$ e
      $P_{\mathsf{error}}\to\mathsf{False}$ (e o análogo com $Q_{\mathsf{stop}}$ e $Q_{\mathsf{error}}$ no sistema
      orientado às pós-condições).
    * **Duas orientações:** em $P_\ell$ (pré) as variáveis descrevem os estados à entrada de cada local e a guarda
      avalia-se em $\mathsf{X}'$; em $Q_\ell$ (pós) descrevem os estados à saída e a guarda avalia-se em $\mathsf{X}$.
      Em ambos, `stop` exige $\varphi$ e `error` é inacessível.
    * **Correção parcial vs. segurança:** o sistema de CHCs tem modelo se e só se o CFA é parcialmente correto
      **e** seguro.

    ---

    ## Método
    1. Modelar o programa como CFA e calcular $\mathsf{wp}_\ell$ por local.
    2. Gerar os dois sistemas de CHCs a partir do CFA e resolvê-los com o Spacer.
    3. Deduzir $B_{\max}(w)$ por raciocínio e confirmá-lo por execução direta e por CHCs.
    4. Provar a terminação com uma função de *ranking*.

    ---

    ## Validação e Testes Automáticos
    1. **CFA e `wp`:** a estrutura do CFA está correta, o `wp` coincide com a sua definição relacional, e a composição
       de `corpo2` e `corpo1` dá a condição exata de não-*overflow* $s+t+2\le 2^w-1$.
    2. **Execução do CFA** para todos os $0\le n<2^w$ com $w$ pequeno: quando termina em `stop`, o resultado coincide
       com `math.isqrt(n)`, e as versões `BitVec` e `Int` terminam sempre no mesmo local.
    3. **Execução direta do programa** para todos os $0\le n<2^w$ com $w\le 12$: o resultado coincide com
       `math.isqrt(n)` quando não há *overflow*, e o menor $n$ que provoca *overflow* é consistente com $B_{\max}(w)$.
    4. **Modelo do Spacer** (quando `sat`): substituído nas CHCs, torna cada uma delas uma fórmula válida.
    5. **Traço de erro** com $B_{\max}+1$: é um traço do CFA, respeita guardas e transições e termina em `error`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Alínea 1: O CFA

    ## Modelação
    O estado do programa é o vetor $\mathsf{X}=(n,r,s,t)$. A variável $n$ é o *input* de que se calcula a raiz:
    é escolhida no início (`havoc`), restringida por `assume 0 <= n < B`, e nunca mais muda.

    O CFA tem **seis locais**. O corpo do ciclo foi dividido em **dois locais**, um por linha do programa:

    | local | corresponde a |
    |---|---|
    | `system` | `INPUT n` e `assume`, seguidos de `r, s, t = 0, 1, 1` |
    | `do` | o teste `while s <= n` |
    | `corpo1` | `r, t = r + 1, t + 2` |
    | `corpo2` | `s = s + t` (com o `t` já atualizado) |
    | `stop` | `OUTPUT r`, onde se exige a pós-condição $\varphi \equiv r^2 \le n < (r+1)^2$ |
    | `error` | *overflow* na soma $s+t$ |

    Cada local $\ell$ tem uma relação de transição $\mathsf{T}_\ell(\mathsf{X},\mathsf{X}')$, e cada ramo
    $\ell\to\ell'$ tem uma guarda $\mathsf{sw}_{\ell,\ell'}$ avaliada no estado **depois** de $\mathsf{T}_\ell$,
    isto é, em $\mathsf{X}'$. É a convenção das cláusulas
    $\mathsf{T}_\ell(\mathsf{X},\mathsf{X}')\land\mathsf{sw}_{\ell,\ell'}(\mathsf{X}')\land P_\ell(\mathsf{X})\to P_{\ell'}(\mathsf{X}')$.

    O *weakest pre-condition* de um local obtém-se das transformações do enunciado teórico
    (atribuição, guarda, escolha e `havoc`):

    $$\mathsf{wp}_\ell(Q)\;\equiv\;\mathsf{wp}_{\mathsf{T}_\ell}\Big(\bigwedge_{\ell\to\ell'}\big(\mathsf{sw}_{\ell,\ell'}\to Q_{\ell'}\big)\Big)$$

    Aos locais terminais associam-se predicados **constantes**, que dependem do problema:

    * **correção e segurança:** $\mathsf{stop}\equiv\varphi$ e $\mathsf{error}\equiv\mathsf{False}$;
    * **procura de erros** (como na ficha 11): $\mathsf{stop}\equiv\mathsf{False}$ e $\mathsf{error}\equiv\mathsf{True}$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Diagrama e Tabela do CFA

    Para respeitar a ordem sequencial das atribuições no corpo do ciclo (`r, t = r + 1, t + 2` seguido de `s = s + t`), o autómato utiliza **6 locais**: `system` (inicial), `do` (guarda do ciclo), `corpo1` (atualização de `r` e `t`), `corpo2` (atualização de `s` e deteção de *overflow*), `stop` e `error` (terminais).

    ```text
                          (r,s,t = 0,1,1)   0 <= n < B
       [system] ---------------------------------------------> [do]
                                                              /    \
                                                      s <= n /      \ s > n
                                                            v        v
                                                      [corpo1]     [stop]
                                                         |
                                                    True | (r'=r+1, t'=t+2)
                                                         v
                                                      [corpo2] (s'=s+t)
                                                      /      \
                                       s' <= 2^w - 1 /        \ s' > 2^w - 1
                                                    v          v
                                                  [do]       [error]
    ```

    Seja $L = 2^w - 1$ e $\mathsf{same}(V) \equiv \bigwedge_{v \in V} v' = v$. A tabela seguinte resume as relações de transição $\mathsf{T}_\ell(\mathsf{X},\mathsf{X}')$, as guardas $\mathsf{sw}_{\ell,\ell'}(\mathsf{X}')$ e o transformador *weakest precondition* $\mathsf{wp}_\ell(Q)$ para um vetor de predicados $Q = (Q_\ell)_{\ell \in \mathsf{Loc}}$:

    | Local $\ell$ | Relação de transição $\mathsf{T}_\ell(\mathsf{X},\mathsf{X}')$ | Ramos $(\ell, \ell')$ | Guarda $\mathsf{sw}_{\ell,\ell'}(\mathsf{X}')$ | Transformador $\mathsf{wp}_\ell(Q)$ |
    | :--- | :--- | :--- | :--- | :--- |
    | `system` | $r'=0 \land s'=1 \land t'=1$ *(havoc de $n$)* | `("system", "do")` | $0 \le n' < B$ | $\forall n'.\; (0 \le n' < B \to Q_{\mathsf{do}}[n \mapsto n', r \mapsto 0, s \mapsto 1, t \mapsto 1])$ |
    | `do` | $\mathsf{same}(n, r, s, t)$ | `("do", "corpo1")`<br>`("do", "stop")` | $s' \le n'$<br>$s' > n'$ | $(s \le n \to Q_{\mathsf{corpo1}}) \land (s > n \to Q_{\mathsf{stop}})$ |
    | `corpo1` | $r' = r + 1 \land t' = t + 2 \land \mathsf{same}(n, s)$ | `("corpo1", "corpo2")` | $\mathsf{True}$ | $Q_{\mathsf{corpo2}}[r \mapsto r + 1,\, t \mapsto t + 2]$ |
    | `corpo2` | $s' = s + t \land \mathsf{same}(n, r, t)$ | `("corpo2", "do")`<br>`("corpo2", "error")` | $s' \le L$<br>$s' > L$ | $(s + t \le L \to Q_{\mathsf{do}}[s \mapsto s + t]) \land (s + t > L \to Q_{\mathsf{error}}[s \mapsto s + t])$ |
    | `stop` | $\mathsf{same}(n, r, s, t)$ | *(terminal)* | — | $Q_{\mathsf{stop}}$ |
    | `error` | $\mathsf{same}(n, r, s, t)$ | *(terminal)* | — | $Q_{\mathsf{error}}$ |
    """)


@app.cell
def _():
    class CFA:
        """Control Flow Automaton parametrizado por w (par), B e tipo ('BitVec' ou 'Int')."""

        def __init__(self, w, B, tipo="BitVec"):
            assert w % 2 == 0 and w >= 2, "w tem de ser um inteiro par >= 2"
            assert tipo in ("BitVec", "Int"), "tipo deve ser 'BitVec' ou 'Int'"

            self.w = w
            self.B = B
            self.tipo = tipo
            self.nomes = ["n", "r", "s", "t"]
            self.locais = ["system", "do", "corpo1", "corpo2", "stop", "error"]
            self.init = "system"
            self.stop = "stop"
            self.error = "error"

            if tipo == "BitVec":
                self.w_ext = w + 2
                self.sort = z3.BitVecSort(self.w_ext)
                self.X = {k: z3.BitVec(k, self.w_ext) for k in self.nomes}
                self.Xp = {k: z3.BitVec(k + "'", self.w_ext) for k in self.nomes}
            else:
                self.w_ext = None
                self.sort = z3.IntSort()
                self.X = {k: z3.Int(k) for k in self.nomes}
                self.Xp = {k: z3.Int(k + "'") for k in self.nomes}

            self.V = [self.X[k] for k in self.nomes]
            self.Vp = [self.Xp[k] for k in self.nomes]
            self._construir_relacoes()

        def val(self, c):
            return (
                z3.BitVecVal(c, self.w_ext) if self.tipo == "BitVec" else z3.IntVal(c)
            )

        def lt(self, a, b):
            return z3.ULT(a, b) if self.tipo == "BitVec" else (a < b)

        def le(self, a, b):
            return z3.ULE(a, b) if self.tipo == "BitVec" else (a <= b)

        def gt(self, a, b):
            return z3.UGT(a, b) if self.tipo == "BitVec" else (a > b)

        def same(self, *vs):
            return z3.And([self.Xp[v] == self.X[v] for v in vs])

        def linha(self, f):
            """Renomeia variáveis X para X' numa fórmula f(X)."""
            return z3.substitute(f, *zip(self.V, self.Vp))

        def _guarda_limite_B(self, n_var):
            """Codifica 0 <= n < B de forma segura mesmo se B >= 2^(w+2) em BitVec."""
            if self.tipo == "Int":
                return z3.And(n_var >= 0, n_var < self.B)
            if self.B <= 0:
                return z3.BoolVal(False)
            if self.B >= (1 << self.w_ext):
                return z3.BoolVal(True)
            return z3.ULT(n_var, self.val(self.B))

        def _construir_relacoes(self):
            X, Xp = self.X, self.Xp
            self.L = self.val((1 << self.w) - 1)

            # Relações de transição T_l(X, X') por local
            self.T = {
                "system": z3.And(
                    Xp["r"] == self.val(0),
                    Xp["s"] == self.val(1),
                    Xp["t"] == self.val(1),
                ),
                "do": self.same(*self.nomes),
                "corpo1": z3.And(
                    Xp["r"] == X["r"] + self.val(1),
                    Xp["t"] == X["t"] + self.val(2),
                    self.same("n", "s"),
                ),
                "corpo2": z3.And(
                    Xp["s"] == X["s"] + X["t"],
                    self.same("n", "r", "t"),
                ),
                "stop": self.same(*self.nomes),
                "error": self.same(*self.nomes),
            }

            # Ramos (l, l'); as guardas estão no método sw
            self.arestas = [
                ("system", "do"),
                ("do", "corpo1"),
                ("do", "stop"),
                ("corpo1", "corpo2"),
                ("corpo2", "do"),
                ("corpo2", "error"),
            ]

        def sw(self, aresta, S=None):
            """Guarda sw_{l,l'} do ramo `aresta`, avaliada no estado S (por defeito X')."""
            S = self.Xp if S is None else S
            if aresta == ("system", "do"):
                return self._guarda_limite_B(S["n"])  # assume 0 <= n < B
            if aresta == ("do", "corpo1"):
                return self.le(S["s"], S["n"])  # s <= n
            if aresta == ("do", "stop"):
                return self.gt(S["s"], S["n"])  # s > n
            if aresta == ("corpo1", "corpo2"):
                return z3.BoolVal(True)
            if aresta == ("corpo2", "do"):
                return self.le(S["s"], self.L)  # s' <= 2^w - 1
            if aresta == ("corpo2", "error"):
                return self.gt(S["s"], self.L)  # s' > 2^w - 1 (overflow)
            raise ValueError(f"Ramo desconhecido: {aresta}")

        def entradas(self, l):
            """Devolve os ramos (a, l) que chegam ao local l."""
            return [(a, b) for (a, b) in self.arestas if b == l]

        def saidas(self, l):
            """Devolve os ramos (l, b) que partem do local l."""
            return [(a, b) for (a, b) in self.arestas if a == l]

        def phi(self, S=None):
            """Pós-condição r^2 <= n < (r + 1)^2, estendendo bits em BitVec para evitar overflow."""
            S = self.X if S is None else S
            if self.tipo == "BitVec":
                ext = self.w_ext + 1  # estende de w+2 para 2(w+2)+1 bits
                n = z3.ZeroExt(ext, S["n"])
                r = z3.ZeroExt(ext, S["r"])
                um = z3.BitVecVal(1, 2 * self.w_ext + 1)
                return z3.And(z3.ULE(r * r, n), z3.ULT(n, (r + um) * (r + um)))
            return z3.And(
                S["r"] * S["r"] <= S["n"], S["n"] < (S["r"] + 1) * (S["r"] + 1)
            )

        def wp(self, l, Q):
            """Transformador weakest precondition wp_l(Q).
            Aceita um predicado único Q(X) ou um dicionário {local: predicado}."""
            assert l in self.locais, f"Local desconhecido: {l}"
            X, Xp = self.X, self.Xp

            def alvo(m):
                return Q[m] if isinstance(Q, dict) else Q

            if l in (self.stop, self.error):
                return alvo(l)

            if l == self.init:
                q_sub = z3.substitute(
                    alvo("do"),
                    (X["n"], Xp["n"]),
                    (X["r"], self.val(0)),
                    (X["s"], self.val(1)),
                    (X["t"], self.val(1)),
                )
                guarda = self._guarda_limite_B(Xp["n"])
                return z3.ForAll([Xp["n"]], z3.Implies(guarda, q_sub))

            # Atribuições determinísticas X' = exp(X) de cada local interno
            subs_local = {
                "do": [],
                "corpo1": [
                    (X["r"], X["r"] + self.val(1)),
                    (X["t"], X["t"] + self.val(2)),
                ],
                "corpo2": [(X["s"], X["s"] + X["t"])],
            }[l]

            termos = []
            for aresta in self.saidas(l):
                _, destino = aresta
                g_pre = (
                    z3.substitute(self.sw(aresta, X), *subs_local)
                    if subs_local
                    else self.sw(aresta, X)
                )
                q_pre = (
                    z3.substitute(alvo(destino), *subs_local)
                    if subs_local
                    else alvo(destino)
                )
                termos.append(z3.Implies(g_pre, q_pre))

            return (
                z3.simplify(z3.And(termos))
                if len(termos) > 1
                else z3.simplify(termos[0])
            )

        def passo(self, l, estado):
            """Aplica T_l a um estado concreto (dict nome -> int) e escolhe o ramo cuja guarda é verdadeira.
            Devolve (próximo local, novo estado); o local é None se nenhuma guarda é verdadeira.
            """
            s = z3.Solver()
            for v in self.nomes:
                s.add(self.X[v] == self.val(estado[v]))
            s.add(self.T[l])
            if l == self.init:
                s.add(
                    self.Xp["n"] == self.val(estado["n"])
                )  # valor escolhido para o havoc de n
            assert s.check() == z3.sat
            m = s.model()
            post = {
                v: m.eval(self.Xp[v], model_completion=True).as_long()
                for v in self.nomes
            }
            S = {v: self.val(post[v]) for v in self.nomes}
            for e in self.saidas(l):
                if z3.is_true(z3.simplify(self.sw(e, S))):
                    return e[1], post
            return None, post

        def executa(self, n, max_passos=10_000):
            """Executa o CFA para o input n. Devolve o traço [(local, estado)]."""
            estado = {"n": n, "r": 0, "s": 1, "t": 1}
            l = self.init
            traco = [(l, dict(estado))]
            while l not in (self.stop, self.error) and len(traco) < max_passos:
                l, estado = self.passo(l, estado)
                if l is None:
                    traco.append(("bloqueado", dict(estado)))
                    break
                traco.append((l, dict(estado)))
            return traco

    # Instâncias de referência para inspeção
    cfa_bv4 = CFA(w=4, B=9, tipo="BitVec")
    cfa_int4 = CFA(w=4, B=9, tipo="Int")
    return CFA, cfa_bv4, cfa_int4


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    Nesta parte construímos a classe `CFA`, parametrizada por `w`, `B` e `tipo` (`"BitVec"` ou `"Int"`), que servirá de base às restantes alíneas:

    * **Espaço de variáveis (`X` e `Xp`):** Para `tipo == "BitVec"`, criam-se vetores de bits sem sinal com `w_ext = w + 2` bits, garantindo que as somas intermediárias ($t + 2$ e $s + t$) nunca dão a volta antes do teste explícito de *overflow* ($s' > 2^w - 1$). As comparações utilizam sempre os operadores sem sinal `ULT`, `ULE` e `UGT`.
    * **Transições (`T`) e Guardas (`sw`):**
        * Em `system`, `n` sofre atribuição não-determinística (`havoc(n)`) e `r`, `s` e `t` recebem $(0, 1, 1)$. O ramo `("system", "do")` restringe apenas $0 \le n' < B$.
        * O corpo do ciclo é partido em `corpo1` (atualiza $r' = r + 1$ e $t' = t + 2$) e `corpo2` (atualiza $s' = s + t$, já com o novo valor de $t$, e encaminha para `do` se $s' \le 2^w - 1$ ou para `error` se $s' > 2^w - 1$).
    * **Pós-condição (`phi`):** Codifica $r^2 \le n < (r+1)^2$. No modo `BitVec`, estendem-se os operandos com `ZeroExt` para $2(w+2)+1$ bits, assegurando que os quadrados são avaliados sem perda de precisão nem *wrap-around*.
    * **Transformador `wp(l, Q)`:** Implementa as regras de *weakest precondition* sobre o CFA: substituição sintática nas atribuições (`corpo1`, `corpo2`), implicação nas guardas (`do`, `corpo2`), conjunção nos pontos de escolha e quantificação universal $\forall n'$ no `havoc(n)` de `system`. Aceita tanto um predicado único `Q` como um dicionário `{local: predicado}`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes do CFA e de `wp`
    """)


@app.cell
def _(CFA, cfa_bv4, cfa_int4):
    def equiv_z3(f1, f2):
        s = z3.Solver()
        s.add(f1 != f2)
        return s.check() == z3.unsat

    def teste_estrutura_cfa():
        assert cfa_bv4.locais == ["system", "do", "corpo1", "corpo2", "stop", "error"]
        assert len(cfa_bv4.arestas) == 6
        assert cfa_bv4.X["n"].size() == 6  # w + 2 = 4 + 2 = 6 bits
        assert z3.is_int(cfa_int4.X["n"])
        print("CFA: 6 locais, 6 ramos, BitVec(w+2) e Int validados")

    def teste_wp_semantica():
        """Verifica que wp(l, Q) coincide com ∀X'. ∧ (T_l(X,X') ∧ sw_{l,l'}(X') → Q_{l'}(X'))."""
        for cfa in (cfa_bv4, cfa_int4):
            X, Xp = cfa.X, cfa.Xp
            Q_map = {
                "do": cfa.le(X["s"], X["n"] + cfa.val(1)),
                "corpo1": cfa.gt(X["t"], cfa.val(0)),
                "corpo2": cfa.gt(X["r"], cfa.val(0)),
                "stop": cfa.phi(X),
                "error": z3.BoolVal(False),
            }
            for l in cfa.locais:
                wp_calc = cfa.wp(l, Q_map)
                saidas = cfa.saidas(l)
                if not saidas:
                    wp_sem = Q_map[l]
                else:
                    conj = z3.And(
                        [
                            z3.Implies(
                                z3.And(cfa.T[l], cfa.sw(e, Xp)), cfa.linha(Q_map[e[1]])
                            )
                            for e in saidas
                        ]
                    )
                    wp_sem = z3.ForAll(cfa.Vp, conj)
                assert equiv_z3(
                    wp_calc, wp_sem
                ), f"Falha de equivalência em {cfa.tipo}, local {l}"
        print(
            "wp(l, Q): equivalente à definição relacional em todos os locais (BitVec e Int)"
        )

    def teste_wp_passo_ciclo():
        """Verifica que evitar error numa iteração do ciclo equivale a s + (t + 2) <= 2^w - 1."""
        for tipo in ("BitVec", "Int"):
            cfa = CFA(w=4, B=16, tipo=tipo)
            X = cfa.X
            # Pós-condição após corpo2: seguro em do (True), proibido em error (False)
            Q_pos_corpo2 = {"do": z3.BoolVal(True), "error": z3.BoolVal(False)}
            wp_c2 = cfa.wp("corpo2", Q_pos_corpo2)
            wp_c1 = cfa.wp("corpo1", {"corpo2": wp_c2})
            esperado = cfa.le(X["s"] + X["t"] + cfa.val(2), cfa.val(15))
            assert equiv_z3(wp_c1, esperado), f"Falha no passo do ciclo ({tipo})"
        print(
            "wp(corpo1 ∘ corpo2): condição exata de não-overflow s + t + 2 <= 2^w - 1 verificada"
        )

    def teste_execucao():
        """Para todo 0 <= n < 2^w: o CFA termina, e em stop r = isqrt(n). Int e BitVec coincidem."""
        for w in (2, 4):
            finais = {}
            for tipo in ("BitVec", "Int"):
                cfa = CFA(w, 2**w, tipo)
                finais[tipo] = {}
                for n in range(2**w):
                    final, est = cfa.executa(n)[-1]
                    assert final in ("stop", "error"), (tipo, w, n, final)
                    if final == "stop":
                        assert est["r"] == math.isqrt(n), (tipo, w, n)
                    finais[tipo][n] = final
            assert (
                finais["BitVec"] == finais["Int"]
            ), f"BitVec e Int discordam para w={w}"
        print(
            "Execução do CFA: r = isqrt(n) em stop, e BitVec e Int terminam no mesmo local"
        )

    teste_estrutura_cfa()
    teste_wp_semantica()
    teste_wp_passo_ciclo()
    teste_execucao()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    Nesta parte validamos a modelação do CFA e o cálculo de `wp`:

    * **`teste_estrutura_cfa`:** confirma os 6 locais, os 6 ramos, a largura de $w+2$ bits no modo `BitVec` e o tipo inteiro matemático no modo `Int`.
    * **`teste_wp_semantica`:** verifica, usando o Z3, que a fórmula devolvida por `cfa.wp(l, Q)` é logicamente equivalente à definição semântica $\forall \mathsf{X}'. \bigwedge_{(\ell,\ell')} \big(\mathsf{T}_\ell(\mathsf{X},\mathsf{X}') \land \mathsf{sw}_{\ell,\ell'}(\mathsf{X}') \to Q_{\ell'}(\mathsf{X}')\big)$ para todos os locais e em ambos os tipos de variáveis (`BitVec` e `Int`).
    * **`teste_wp_passo_ciclo`:** compõe `wp` de trás para a frente ao longo de uma iteração (`corpo2` seguido de `corpo1`), confirmando que a condição mais fraca à entrada do corpo do ciclo para não atingir `error` é precisamente $s + (t + 2) \le 2^w - 1$, respeitando a ordem sequencial das atribuições.
    * **`teste_execucao`:** executa o CFA com valores concretos, aplicando $\mathsf{T}_\ell$ e escolhendo o ramo cuja guarda é verdadeira. Para todos os $0\le n<2^w$ (com $w=2,4$) confirma-se que o CFA termina em `stop` ou `error`, que em `stop` o resultado é `math.isqrt(n)`, e que as versões `BitVec` e `Int` terminam sempre no mesmo local. Valida a escolha dos $w+2$ bits.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 2: Sistemas de CHCs e Spacer

    ## Formulação dos dois sistemas
    A partir do `CFA` construído na Alínea 1, geram-se dois sistemas equivalentes de *Constrained Horn Clauses*:

    1. **Orientado às pré-condições (`chcs_pre`):** introduz uma variável de predicado $P_\ell(\mathsf{X})$ por local (estados **à entrada** de $\ell$):
       $$\begin{aligned}
       \mathsf{True} &\to P_{\mathsf{system}}(\mathsf{X}) \\
       \mathsf{T}_\ell(\mathsf{X},\mathsf{X}') \land \mathsf{sw}_{\ell,\ell'}(\mathsf{X}') \land P_\ell(\mathsf{X}) &\to P_{\ell'}(\mathsf{X}') \qquad \text{para cada ramo } (\ell,\ell') \\
       \neg\varphi(\mathsf{X}) \land P_{\mathsf{stop}}(\mathsf{X}) &\to \mathsf{False} \\
       P_{\mathsf{error}}(\mathsf{X}) &\to \mathsf{False}
       \end{aligned}$$

    2. **Orientado às pós-condições (`chcs_pos`):** introduz uma variável de predicado $Q_\ell(\mathsf{X})$ por local (estados **à saída** de $\ell$):
       $$\begin{aligned}
       \mathsf{T}_{\mathsf{system}}(\mathsf{X},\mathsf{X}') &\to Q_{\mathsf{system}}(\mathsf{X}') \\
       \mathsf{T}_{\ell'}(\mathsf{X},\mathsf{X}') \land \mathsf{sw}_{\ell,\ell'}(\mathsf{X}) \land Q_\ell(\mathsf{X}) &\to Q_{\ell'}(\mathsf{X}') \qquad \text{para cada ramo } (\ell,\ell') \\
       \neg\varphi(\mathsf{X}) \land Q_{\mathsf{stop}}(\mathsf{X}) &\to \mathsf{False} \\
       Q_{\mathsf{error}}(\mathsf{X}) &\to \mathsf{False}
       \end{aligned}$$

    Em ambos os sistemas, a existência de modelo (`sat`) garante simultaneamente a **segurança** ($P_{\mathsf{error}} \equiv Q_{\mathsf{error}} \equiv \mathsf{False}$) e a **correção parcial** (em `stop` vale sempre $\varphi \equiv r^2 \le n < (r+1)^2$).
    """)


@app.cell
def _():
    def _gerar_chcs(cfa, abordagem):
        """Constrói o sistema de CHCs ('pre' ou 'post') a partir de um objeto CFA."""
        assert abordagem in ("pre", "post")
        prefixo = "P_" if abordagem == "pre" else "Q_"
        preds = {
            l: z3.Function(prefixo + l, *[cfa.sort] * len(cfa.nomes), z3.BoolSort())
            for l in cfa.locais
        }
        allv = cfa.V + cfa.Vp
        abertas, nomes = [], []

        for l, m in cfa.arestas:
            if abordagem == "pre":
                corpo = z3.And(preds[l](*cfa.V), cfa.T[l], cfa.sw((l, m), cfa.Xp))
            else:
                corpo = z3.And(preds[l](*cfa.V), cfa.sw((l, m), cfa.X), cfa.T[m])
            abertas.append(z3.Implies(corpo, preds[m](*cfa.Vp)))
            nomes.append(f"ramo ({l} -> {m})")

        if abordagem == "pre":
            abertas.append(preds[cfa.init](*cfa.V))
            nomes.append("inicial: True -> P_system(X)")
        else:
            abertas.append(z3.Implies(cfa.T[cfa.init], preds[cfa.init](*cfa.Vp)))
            nomes.append("inicial: T_system(X,X') -> Q_system(X')")

        abertas.append(
            z3.Implies(z3.And(z3.Not(cfa.phi(cfa.X)), preds[cfa.stop](*cfa.V)), False)
        )
        nomes.append("stop: ~phi(X) /\\ stop(X) -> False")

        abertas.append(z3.Implies(preds[cfa.error](*cfa.V), False))
        nomes.append("error: error(X) -> False")

        clausulas = [z3.ForAll(allv, c) for c in abertas]
        return {
            "cfa": cfa,
            "abordagem": abordagem,
            "preds": preds,
            "clausulas": clausulas,
            "clausulas_abertas": abertas,
            "vars": allv,
            "nomes": nomes,
        }

    def chcs_pre(cfa):
        """Gera o sistema de CHCs orientado às pré-condições (P_l)."""
        return _gerar_chcs(cfa, "pre")

    def chcs_pos(cfa):
        """Gera o sistema de CHCs orientado às pós-condições (Q_l)."""
        return _gerar_chcs(cfa, "post")

    def bmc_contraexemplo(cfa, max_passos=80):
        """Procura por BMC um traço do CFA que atinja `error` ou viole `phi` em `stop`."""
        cod = {l: i for i, l in enumerate(cfa.locais)}

        def inst(f, A, B):
            return z3.substitute(
                f,
                *zip(cfa.V, [A[k] for k in cfa.nomes]),
                *zip(cfa.Vp, [B[k] for k in cfa.nomes]),
            )

        St = [{k: z3.Const(f"{k}_0", cfa.sort) for k in cfa.nomes}]
        pc = [z3.Int("pc_0")]
        s = z3.Solver()
        s.add(pc[0] == cod[cfa.init])

        for d in range(1, max_passos + 1):
            St.append({k: z3.Const(f"{k}_{d}", cfa.sort) for k in cfa.nomes})
            pc.append(z3.Int(f"pc_{d}"))
            trans_d = z3.Or([
                z3.And(
                    pc[d - 1] == cod[l],
                    pc[d] == cod[m],
                    inst(cfa.T[l], St[d - 1], St[d]),
                    inst(cfa.sw((l, m), cfa.Xp), St[d - 1], St[d]),
                )
                for (l, m) in cfa.arestas
            ])
            s.add(trans_d)

            mau = z3.Or(
                pc[d] == cod[cfa.error],
                z3.And(pc[d] == cod[cfa.stop], z3.Not(inst(cfa.phi(cfa.X), St[d], St[d]))),
            )
            s.push()
            s.add(mau)
            if s.check() == z3.sat:
                m = s.model()
                traco = []
                for i in range(d + 1):
                    loc = cfa.locais[m.eval(pc[i]).as_long()]
                    vals = {
                        k: m.eval(St[i][k], model_completion=True).as_long()
                        for k in cfa.nomes
                    }
                    traco.append((loc, vals))
                return traco
            s.pop()
        return None

    def _interp_para_formula(m, decl, args, visitados=()):
        """Converte a interpretação de `decl` no modelo `m` numa fórmula pura sobre `args`."""
        if decl in visitados:
            return z3.BoolVal(False)
        interp = m.get_interp(decl)
        if interp is None:
            return z3.BoolVal(False)
        if not isinstance(interp, z3.FuncInterp):
            expr = interp
        else:
            subs = [(z3.Var(j, args[j].sort()), args[j]) for j in range(len(args))]
            try:
                expr = z3.substitute(interp.else_value(), *subs)
            except z3.Z3Exception:
                expr = z3.BoolVal(False)
            for i in range(interp.num_entries() - 1, -1, -1):
                e = interp.entry(i)
                cond = z3.And([args[j] == e.arg_value(j) for j in range(len(args))])
                val = z3.substitute(e.value(), *subs)
                expr = z3.If(cond, val, expr)

        for d in m.decls():
            if d != decl and d.arity() > 0 and d.range() == z3.BoolSort() and d not in visitados:
                aux_args = [z3.Const(f"_u{j}", d.domain(j)) for j in range(d.arity())]
                aux_corpo = _interp_para_formula(m, d, aux_args, visitados + (decl,))
                aux_var = z3.substitute(
                    aux_corpo, *[(aux_args[j], z3.Var(j, d.domain(j))) for j in range(d.arity())]
                )
                expr = z3.substitute_funs(expr, (d, aux_var))
        return z3.simplify(expr)

    def spacer(chcs, timeout=10_000):
        """Resolve o sistema de CHCs com o Spacer (timeout em milissegundos).
        Devolve ('sat', modelo), ('unsat', contraexemplo) ou ('unknown', None)."""
        cfa = chcs["cfa"]
        preds = chcs["preds"]
        s = z3.SolverFor("HORN")
        s.set("engine", "spacer")
        s.set("timeout", timeout)
        s.set("xform.inline_eager", False)
        s.set("xform.inline_linear", False)
        s.set("xform.slice", False)

        for c in chcs["clausulas"]:
            s.add(c)

        res = s.check()
        if res == z3.sat:
            m = s.model()
            modelo = {l: _interp_para_formula(m, preds[l], cfa.V) for l in cfa.locais}
            return "sat", modelo
        if res == z3.unsat:
            return "unsat", bmc_contraexemplo(cfa)
        return "unknown", s.reason_unknown()

    def verifica_modelo(chcs, modelo):
        """Substitui cada predicado pela fórmula do modelo e verifica com Z3 se cada CHC é válida."""
        cfa = chcs["cfa"]
        ab = chcs["abordagem"]
        checks = []

        for l, m in cfa.arestas:
            if ab == "pre":
                corpo = z3.And(modelo[l], cfa.T[l], cfa.sw((l, m), cfa.Xp))
            else:
                corpo = z3.And(modelo[l], cfa.sw((l, m), cfa.X), cfa.T[m])
            checks.append((f"ramo ({l} -> {m})", z3.Implies(corpo, cfa.linha(modelo[m]))))

        if ab == "pre":
            checks.append(("inicial: True -> P_system(X)", modelo[cfa.init]))
        else:
            checks.append((
                "inicial: T_system(X,X') -> Q_system(X')",
                z3.Implies(cfa.T[cfa.init], cfa.linha(modelo[cfa.init])),
            ))

        checks.append((
            "stop: ~phi(X) /\\ stop(X) -> False",
            z3.Implies(z3.And(z3.Not(cfa.phi(cfa.X)), modelo[cfa.stop]), False),
        ))
        checks.append(("error: error(X) -> False", z3.Implies(modelo[cfa.error], False)))

        resultados = []
        for nome, fml in checks:
            s = z3.Solver()
            s.set("timeout", 10_000)
            s.add(z3.Not(fml))
            resultados.append((nome, s.check() == z3.unsat))
        return resultados

    return bmc_contraexemplo, chcs_pos, chcs_pre, spacer, verifica_modelo


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`chcs_pre(cfa)` e `chcs_pos(cfa)`** percorrem `cfa.arestas` e geram uma cláusula por ramo, mais as de `system`, `stop` e `error`. Criam uma função `P_l` (ou `Q_l`) por local, com a assinatura dos estados ($n,r,s,t$, em `Int` ou `BitVec`).
    * **`spacer(chcs, timeout)`** resolve o sistema com `SolverFor("HORN")`, que usa o Spacer. Desativa `xform.inline_eager`, `xform.inline_linear` e `xform.slice`, como no `solve_horn` do `CHCs.py`, para que o Spacer não simplifique o sistema antes de o resolver. Devolve:
        * `("sat", modelo)`: uma fórmula por local, sobre as variáveis do estado;
        * `("unsat", contraexemplo)`: um traço do CFA, obtido por BMC;
        * `("unknown", motivo)`: por exemplo, *timeout*.
    * **`_interp_para_formula`** converte a interpretação que o Spacer dá a cada predicado numa fórmula pura sobre as variáveis do estado, substituindo também os predicados auxiliares de que ela dependa.
    * **`bmc_contraexemplo`** desdobra o CFA passo a passo, com uma variável de controlo `pc`, e procura um traço que chegue a `error` ou que chegue a `stop` violando $\varphi$.
    * **`verifica_modelo`** escreve cada CHC com as fórmulas do modelo no lugar dos predicados e prova com o Z3 que é **válida** (a negação é insatisfazível). É a verificação independente do modelo devolvido pelo Spacer.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes das CHCs e Limites do Spacer (`BitVec` vs. `Int`)
    """)


@app.cell
def _(CFA, chcs_pos, chcs_pre, spacer, verifica_modelo):
    def testar_experiencias_spacer(timeout_ms=3_000):
        cenarios = [
            (2, 1, "seguro"),     # B_max(2) = 1
            (2, 2, "inseguro"),   # B_max(2) + 1 = 2
            (4, 9, "seguro"),     # B_max(4) = 9
            (4, 10, "inseguro"),  # B_max(4) + 1 = 10
            (6, 49, "seguro"),    # B_max(6) = 49
            (8, 225, "seguro"),   # B_max(8) = 225
        ]

        cabecalho = (
            f"{'w':>2} | {'B':>4} | {'caso':<8} | {'tipo':<6} | "
            f"{'sistema':<7} | {'resultado':<9} | {'tempo (s)':>9} | {'validação'}"
        )
        print(cabecalho)
        print("-" * len(cabecalho))

        linhas = []
        for w, B, esperado in cenarios:
            for tipo in ("BitVec", "Int"):
                cfa = CFA(w=w, B=B, tipo=tipo)
                for ab_nome, gen_fn in (("pre", chcs_pre), ("post", chcs_pos)):
                    sys_chc = gen_fn(cfa)
                    t0 = time.time()
                    res, info = spacer(sys_chc, timeout=timeout_ms)
                    dt = round(time.time() - t0, 3)

                    validado = "-"
                    if res == "sat":
                        checks = verifica_modelo(sys_chc, info)
                        n_ok = sum(1 for _, ok in checks if ok)
                        validado = f"{n_ok}/{len(checks)} CHCs válidas"
                    elif res == "unsat" and info is not None:
                        validado = f"traço ({len(info)} estados) até {info[-1][0]}"
                    elif res == "unknown":
                        validado = f"motivo: {info}"

                    print(
                        f"{w:>2} | {B:>4} | {esperado:<8} | {tipo:<6} | "
                        f"{ab_nome:<7} | {res:<9} | {dt:>9.3f} | {validado}"
                    )
                    linhas.append({
                        "w": w,
                        "B": B,
                        "caso": esperado,
                        "tipo": tipo,
                        "sistema": ab_nome,
                        "resultado": res,
                        "tempo (s)": dt,
                        "validação": validado,
                    })
        return linhas

    resultados_r2 = testar_experiencias_spacer()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Experiência adicional: só segurança (sem a pós-condição)

    Para isolar a causa dos `unknown`, repete-se a experiência com $\varphi\equiv\mathsf{True}$. O sistema de CHCs passa a verificar só a **segurança** (`error` inacessível), e a correção parcial deixa de ser testada. Usam-se só os casos seguros ($B=B_{\max}$) e um limite de 10 s por instância.
    """)


@app.cell
def _(CFA, chcs_pos, chcs_pre, spacer):
    def experiencia_sem_phi(timeout_ms=10_000):
        """Só segurança: a pós-condição phi é substituída por True."""

        def sem_phi(S=None):
            return z3.BoolVal(True)

        print(f"{'w':>2} | {'B':>4} | {'tipo':<6} | {'sistema':<7} | {'resultado':<9} | {'tempo (s)':>9}")
        for w, B in ((2, 1), (4, 9), (6, 49)):
            for tipo in ("BitVec", "Int"):
                cfa = CFA(w=w, B=B, tipo=tipo)
                cfa.phi = sem_phi
                for ab_nome, gen_fn in (("pre", chcs_pre), ("post", chcs_pos)):
                    t0 = time.time()
                    res, info = spacer(gen_fn(cfa), timeout=timeout_ms)
                    print(f"{w:>2} | {B:>4} | {tipo:<6} | {ab_nome:<7} | {res:<9} | {time.time() - t0:>9.3f}")


    experiencia_sem_phi()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Análise dos resultados e limites encontrados

    **Experiência 1: sistema completo** (segurança e correção parcial, com $\varphi$), limite de 3 s por instância, $B=B_{\max}$ nos casos seguros e $B_{\max}+1$ nos inseguros:

    | | $w=2$ | $w=4$ | $w=6,\,8$ |
    |---|---|---|---|
    | `BitVec`, pré | `sat` ($B_{\max}$) e `unsat` ($B_{\max}+1$) | `unknown` ($B_{\max}$) e `unsat` ($B_{\max}+1$, traço de 11 estados em 2,6 s) | `unknown` (*timeout*) em todos os casos |
    | `BitVec`, pós | `sat` ($B_{\max}$) e `unsat` ($B_{\max}+1$) | `unknown` (*timeout*) em ambos os casos | `unknown` (*timeout*) em todos os casos |
    | `Int`, pré | `unknown` (*timeout*) | `unknown` (*timeout*) | `unknown` (*timeout*) |
    | `Int`, pós | `unknown` (*Stuck on a lemma*) | `unknown` (*Stuck on a lemma*) | `unknown` (*Stuck on a lemma*) |

    **Experiência 2: só segurança** ($\varphi\equiv\mathsf{True}$), limite de 10 s, casos seguros ($B=B_{\max}$):

    | $w$ | $B$ | `BitVec` pré | `BitVec` pós | `Int` pré | `Int` pós |
    |---|---|---|---|---|---|
    | 2 | 1 | `sat` (1,3 s) | `sat` (1,4 s) | `sat` (1,5 s) | `sat` (1,3 s) |
    | 4 | 9 | `sat` (2,9 s) | `sat` (2,8 s) | `sat` (1,7 s) | `sat` (1,7 s) |
    | 6 | 49 | `unknown` (10 s) | `unknown` (10 s) | `sat` (3,4 s) | `sat` (4,1 s) |

    1. **Validação dos modelos.** Na experiência 1, os modelos `sat` ($w=2$, `BitVec`) tornam as 9 CHCs válidas, confirmado pelo Z3. Nos casos inseguros resolvidos (`w=2` em `pre`/`post` e `w=4` em `pre`), o contra-exemplo atinge `error` exatamente com $n=B_{\max}(w)$.
    2. **`BitVec`: o espaço de estados limita.** Com $\varphi$, o Spacer prova `sat` apenas para $w=2$, embora ainda consiga refutar `w=4, B=10` no sistema `pre`. Sem $\varphi$, resolve até $w=4$ mas esgota o tempo em $w=6$ ($4 \times 8 = 32$ bits de estado), mostrando que a explosão do espaço de estados é o principal limite, agravada pelas multiplicações em $2(w+2)+1$ bits de $\varphi$.
    3. **`Int`: a pós-condição não-linear é o obstáculo.** Com $\varphi$ não se resolveu nenhuma instância, nem com $w=2$. Sem $\varphi$, o Spacer prova a segurança para $w=2,4,6$ em 1,3 a 4,1 s, nos dois sistemas. Isto confirma que a dificuldade em `Int` reside na não-linearidade de $r^2\le n<(r+1)^2$ e não no controlo do *overflow*.
    4. **Cautela.** Um `unknown` por *timeout* indica apenas que o Spacer não convergiu dentro do limite fixado, não que o sistema seja irresolúvel.
    5. **Consequência para a alínea 3.** A segurança com $B_{\max}$ pode ser obtida pelo Spacer em `Int` sem $\varphi$ (até $w=6$) e em `BitVec` até $w=4$. Para o sistema completo, com correção parcial e para qualquer $w$, prova-se verificando com o Z3 que o invariante proposto é indutivo. A insegurança com $B_{\max}+1$ demonstra-se por BMC até `error`.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 3: Limite de segurança $B_{\max}(w)$

    ## Dedução matemática de $B_{\max}(w)$

    Acompanhemos os valores das variáveis no local `do` ao fim de $k \ge 0$ iterações completas do ciclo:
    * Antes da 1.ª iteração ($k = 0$): $r_0 = 0$, $s_0 = 1$, $t_0 = 1$.
    * Como a soma dos $k + 1$ primeiros números ímpares é $(k + 1)^2$, mantém-se o invariante:
      $$r_k = k, \qquad t_k = 2k + 1, \qquad s_k = (k + 1)^2.$$

    Na iteração seguinte (executada se e só se $s_k \le n$), `corpo1` atualiza $r_{k+1} = k + 1$ e $t_{k+1} = 2k + 3$, e `corpo2` calcula:
    $$s_{k+1} = s_k + t_{k+1} = (k + 1)^2 + (2k + 3) = (k + 2)^2.$$

    O *overflow* ocorre em `corpo2` quando $s_{k+1} > 2^w - 1$, isto é, $(k + 2)^2 \ge 2^w$. Como $w$ é **par**, $2^{w/2}$ é um inteiro exato, pelo que:
    $$(k + 2)^2 \ge 2^w \;\iff\; k + 2 \ge 2^{w/2} \;\iff\; k \ge 2^{w/2} - 2.$$

    Assim, a **primeira iteração capaz de provocar *overflow*** é a de índice $k = 2^{w/2} - 2$ (onde $s_{k+1} = (2^{w/2})^2 = 2^w > 2^w - 1$). Essa iteração é executada se e só se a guarda $s_k \le n$ for verdadeira para $k = 2^{w/2} - 2$, ou seja:
    $$n \ge s_{2^{w/2}-2} = \big(2^{w/2} - 1\big)^2.$$

    Como a pré-condição impõe $0 \le n < B$:
    * Para $B = B_{\max}(w) = (2^{w/2} - 1)^2$, todos os *inputs* admissíveis satisfazem $n < (2^{w/2} - 1)^2$; o ciclo termina antes da iteração $k = 2^{w/2} - 2$, com $s \le (2^{w/2} - 1)^2 < 2^w - 1$, e **nunca ocorre *overflow***.
    * Para $B = B_{\max}(w) + 1$, o *input* $n = (2^{w/2} - 1)^2$ é admissível e atinge `error` na iteração $k = 2^{w/2} - 2$.

    $$\boxed{B_{\max}(w) = \big(2^{w/2} - 1\big)^2}$$

    | $w$ | $2^w - 1$ (capacidade) | $2^{w/2} - 1$ | $B_{\max}(w) = (2^{w/2} - 1)^2$ |
    |---|---|---|---|
    | 2 | 3 | 1 | **1** |
    | 4 | 15 | 3 | **9** |
    | 6 | 63 | 7 | **49** |
    | 8 | 255 | 15 | **225** |
    | 10 | 1023 | 31 | **961** |
    | 12 | 4095 | 63 | **3969** |
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Prova de segurança: invariante indutivo

    Seja $M=2^{w/2}-1$ e $B\le M^2$. Um modelo do sistema orientado às pré-condições é:

    $$\begin{aligned}
    \mathsf{Inv}&\equiv 0\le n<B \,\land\, 0\le r\le M-1 \,\land\, r^2\le n \,\land\, s=(r+1)^2 \,\land\, t=2r+1\\
    P_{\mathsf{system}}&\equiv\mathsf{True},\quad P_{\mathsf{do}}\equiv \mathsf{Inv},\quad P_{\mathsf{corpo1}}\equiv \mathsf{Inv}\land s\le n,\quad P_{\mathsf{stop}}\equiv\mathsf{Inv}\land s>n,\quad P_{\mathsf{error}}\equiv\mathsf{False}\\
    P_{\mathsf{corpo2}}&\equiv 0\le n<B \,\land\, 1\le r\le M-1 \,\land\, r^2\le n \,\land\, s=r^2 \,\land\, t=2r+1
    \end{aligned}$$

    As nove CHCs verificam-se assim:

    1. **`system → do`:** com $(r,s,t)=(0,1,1)$ e $0\le n<B$ vale $\mathsf{Inv}$ (usa $M\ge1$).
    2. **`do → corpo1` e `do → stop`:** acrescentam apenas a guarda $s\le n$ ou $s>n$.
    3. **`corpo1 → corpo2`:** de $s=(r+1)^2\le n<B\le M^2$ sai $r+1<M$, logo $r'=r+1\le M-1$; além disso $r'^2=(r+1)^2=s\le n$, $s'=s=r'^2$ e $t'=t+2=2r'+1$.
    4. **`corpo2 → do`:** $s'=s+t=r^2+2r+1=(r+1)^2$, e $r$, $t$, $n$ mantêm-se.
    5. **`corpo2 → error`:** como $r\le M-1$, $s'=(r+1)^2\le M^2=2^w-2^{w/2+1}+1\le 2^w-1$, pelo que a guarda $s'>2^w-1$ é impossível.
    6. **`stop`:** de $r^2\le n$ e $s=(r+1)^2>n$ sai $\varphi$.
    7. **`error`:** $P_{\mathsf{error}}=\mathsf{False}$.

    O Z3 confirma estas obrigações para $w=2,4,6,8$ (`verifica_modelo`). A prova acima vale para todo $w$ par.
    """)


@app.cell
def _():
    def B_max(w):
        """Maior limite exclusivo B tal que 0 <= n < B nunca provoca overflow."""
        assert w % 2 == 0 and w >= 2, "w tem de ser par >= 2"
        return ((1 << (w // 2)) - 1) ** 2

    def executa_direto(n, w):
        """Executa diretamente o programa original em inteiros sem sinal de w bits.
        Devolve ('stop', r) ou ('error', s)."""
        limite = (1 << w) - 1
        r, s, t = 0, 1, 1
        while s <= n:
            r, t = r + 1, t + 2
            s = s + t
            if s > limite:
                return "error", s
        return "stop", r

    def modelo_indutivo_seguro(cfa):
        """Constrói o invariante da prova manual (vale para qualquer w par) para B <= B_max(w)."""
        M = (1 << (cfa.w // 2)) - 1
        assert cfa.B <= M * M, "O invariante assume B <= B_max(w)"
        X = cfa.X
        n, r, s, t = X["n"], X["r"], X["s"], X["t"]

        # Invariante no local 'do'
        inv_do = z3.And(
            cfa._guarda_limite_B(n),
            cfa.le(cfa.val(0), r),
            cfa.le(r, cfa.val(M - 1)),
            r * r <= n if cfa.tipo == "Int" else z3.ULE(
                z3.ZeroExt(cfa.w_ext + 1, r) * z3.ZeroExt(cfa.w_ext + 1, r),
                z3.ZeroExt(cfa.w_ext + 1, n),
            ),
            s == (r + cfa.val(1)) * (r + cfa.val(1)),
            t == cfa.val(2) * r + cfa.val(1),
        )
        inv_corpo1 = z3.And(inv_do, cfa.le(s, n))
        inv_corpo2 = z3.And(
            cfa._guarda_limite_B(n),
            cfa.le(cfa.val(1), r),
            cfa.le(r, cfa.val(M - 1)),
            r * r <= n if cfa.tipo == "Int" else z3.ULE(
                z3.ZeroExt(cfa.w_ext + 1, r) * z3.ZeroExt(cfa.w_ext + 1, r),
                z3.ZeroExt(cfa.w_ext + 1, n),
            ),
            s == r * r,
            t == cfa.val(2) * r + cfa.val(1),
        )
        inv_stop = z3.And(inv_do, cfa.gt(s, n))

        return {
            "system": z3.BoolVal(True),
            "do": inv_do,
            "corpo1": inv_corpo1,
            "corpo2": inv_corpo2,
            "stop": inv_stop,
            "error": z3.BoolVal(False),
        }

    return B_max, executa_direto, modelo_indutivo_seguro


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`B_max(w)`** implementa a fórmula deduzida, $B_{\max}(w)=(2^{w/2}-1)^2$, e exige $w$ par.
    * **`executa_direto(n, w)`** executa o programa original diretamente em Python, com inteiros sem sinal de $w$ bits. Devolve `("stop", r)` ou `("error", s)`, sendo o erro o *overflow* na soma `s + t`, isto é, $s > 2^w-1$. Serve de referência independente do CFA e das CHCs.
    * **`modelo_indutivo_seguro(cfa)`** constrói o invariante da prova manual como um dicionário `{local: fórmula}`, no mesmo formato dos modelos que o Spacer devolve, por isso pode ser passado diretamente a `verifica_modelo`. Com $M=2^{w/2}-1$ e $B\le M^2$:
        * `do`: $0\le n<B \land 0\le r\le M-1 \land r^2\le n \land s=(r+1)^2 \land t=2r+1$;
        * `corpo1`: o de `do` e a guarda $s\le n$;
        * `corpo2`: $1\le r\le M-1$, $r^2\le n$, $t=2r+1$ e $s=r^2$, porque o `corpo1` já incrementou $r$ mas ainda não atualizou $s$;
        * `stop`: o de `do` e $s>n$;
        * `system`: $\mathsf{True}$; `error`: $\mathsf{False}$.
    * Em `BitVec`, o produto $r\cdot r$ da comparação $r^2\le n$ calcula-se em bits a mais (`ZeroExt`), pelo mesmo motivo que em $\varphi$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes do limite $B_{\max}(w)$: segurança e insegurança
    """)


@app.cell
def _(
    B_max,
    CFA,
    bmc_contraexemplo,
    chcs_pre,
    executa_direto,
    modelo_indutivo_seguro,
    spacer,
    verifica_modelo,
):
    def sem_phi(S=None):
        """phi substituída por True: o BMC só procura o estado error."""
        return z3.BoolVal(True)


    def valida_traco_cfa(cfa, traco):
        """Verifica passo a passo que `traco` é uma execução válida do CFA até `error`."""
        assert len(traco) >= 2, "Traço demasiado curto"
        assert traco[0][0] == cfa.init, f"Local inicial inválido: {traco[0][0]}"
        assert traco[-1][0] == cfa.error, f"Local final esperado 'error', obtido {traco[-1][0]}"

        for i in range(len(traco) - 1):
            l, est = traco[i]
            m, est_next = traco[i + 1]
            assert (l, m) in cfa.arestas, f"Ramo inexistente: {(l, m)}"
            if l == cfa.init:
                est = {**est, "n": est_next["n"]}  # havoc: o n é o valor que o traço escolhe
            prox, post = cfa.passo(l, est)
            assert prox == m and post == est_next, (
                f"Passo inválido em {i}: ({l}, {est}) -> esperado ({prox}, {post}), obtido ({m}, {est_next})"
            )

    def testar_alinea3():
        # 1. Validação exaustiva por execução direta para w <= 12
        print("=== Validação exaustiva em Python (w <= 12) ===")
        for w in (2, 4, 6, 8, 10, 12):
            bmax = B_max(w)
            primeiro_erro = None
            for n in range(1 << w):
                estado, val = executa_direto(n, w)
                if estado == "stop":
                    assert val == math.isqrt(n), f"Erro em isqrt para w={w}, n={n}"
                elif primeiro_erro is None:
                    primeiro_erro = n
            assert primeiro_erro == bmax, f"w={w}: esperado B_max={bmax}, obtido {primeiro_erro}"
            print(f"w={w:>2}: 0..{2**w - 1:<4} testados | isqrt exato | menor n com overflow = {primeiro_erro} == B_max({w})")

        # 2. Segurança (B = B_max) e insegurança (B = B_max + 1)
        print("\n=== Segurança e insegurança ===")
        for w in (2, 4, 6, 8):
            bmax = B_max(w)

            # (a) Segurança: o invariante é um modelo do sistema de CHCs (com phi)
            cfa_seg = CFA(w=w, B=bmax, tipo="Int")
            checks = verifica_modelo(chcs_pre(cfa_seg), modelo_indutivo_seguro(cfa_seg))
            falhas = [nome for nome, ok in checks if not ok]
            assert not falhas, f"Invariante falhou para w={w}, B={bmax}: {falhas}"

            # Confirmação extra pelo Spacer (só segurança), até w = 6
            res_spacer = "-"
            if w <= 6:
                cfa_sp = CFA(w=w, B=bmax, tipo="Int")
                cfa_sp.phi = sem_phi
                res_spacer, _ = spacer(chcs_pre(cfa_sp), timeout=10_000)

            # (b) Insegurança: traço concreto até error, por BMC
            cfa_ins = CFA(w=w, B=bmax + 1, tipo="Int")
            cfa_ins.phi = sem_phi
            traco = bmc_contraexemplo(cfa_ins, max_passos=3 * 2 ** (w // 2) + 6)
            assert traco is not None, f"BMC não encontrou traço para w={w}, B={bmax + 1}"
            valida_traco_cfa(cfa_ins, traco)
            n_cex = traco[1][1]["n"]
            assert n_cex == bmax, f"Contra-exemplo inesperado n={n_cex} != {bmax}"
            print(
                f"w={w:>2}: B={bmax:<3} -> SEGURO ({len(checks)}/{len(checks)} CHCs válidas; Spacer só segurança: {res_spacer}) | "
                f"B={bmax + 1:<3} -> INSEGURO (traço com n={n_cex}, {len(traco)} estados validados)"
            )

        # Traço concreto completo para w=4, B=10
        cfa_w4 = CFA(w=4, B=B_max(4) + 1, tipo="Int")
        cfa_w4.phi = sem_phi
        print("\nTraço de erro concreto para w=4, B=10:")
        for loc, est in bmc_contraexemplo(cfa_w4):
            print(f"  {loc:<7} : {est}")

        # 3. Mesma análise em BitVec (w+2 bits), para w pequeno
        print("\n=== BitVec (w+2 bits), mesmo invariante ===")
        for w in (2, 4):
            bmax = B_max(w)

            cfa_bv = CFA(w=w, B=bmax, tipo="BitVec")
            checks = verifica_modelo(chcs_pre(cfa_bv), modelo_indutivo_seguro(cfa_bv))
            falhas = [nome for nome, ok in checks if not ok]
            assert not falhas, f"Invariante falhou em BitVec para w={w}: {falhas}"

            cfa_bv_ins = CFA(w=w, B=bmax + 1, tipo="BitVec")
            cfa_bv_ins.phi = sem_phi
            traco = bmc_contraexemplo(cfa_bv_ins, max_passos=3 * 2 ** (w // 2) + 6)
            assert traco is not None, f"BMC não encontrou traço em BitVec para w={w}"
            valida_traco_cfa(cfa_bv_ins, traco)
            print(
                f"w={w}: B={bmax} -> SEGURO ({len(checks)}/{len(checks)} CHCs válidas) | "
                f"B={bmax + 1} -> INSEGURO (traço com n={traco[1][1]['n']}, {len(traco)} estados validados)"
            )

    testar_alinea3()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação e análise dos resultados

    * **Execução direta ($w\le12$).** Para $w\in\{2,4,\dots,12\}$ e todos os $0\le n<2^w$, `executa_direto` confirma que: (1) quando o programa termina em `stop`, `r` coincide sempre com `math.isqrt(n)`, e (2) o primeiro $n$ que provoca *overflow* é exatamente $B_{\max}(w) \in \{1, 9, 49, 225, 961, 3969\}$.
    * **Segurança com $B=B_{\max}(w)$ ($w=2,4,6,8$).** O invariante proposto é modelo do sistema `chcs_pre` completo (com $\varphi$): `verifica_modelo` prova com o Z3 que as 9/9 CHCs são válidas, garantindo segurança e correção parcial em conjunto. Como confirmação adicional, o Spacer resolve a segurança isolada ($\varphi\equiv\mathsf{True}$) até $w=6$.
    * **Insegurança com $B=B_{\max}(w)+1$.** O BMC (`bmc_contraexemplo`) encontra um traço válido até `error` (validado passo a passo por `valida_traco_cfa`) de comprimento $3 \cdot 2^{w/2} - 1$ estados ($5, 11, 23$ e $47$ estados para $w=2,4,6,8$), sempre com o único *input* inseguro $n=B_{\max}(w)$. Como `error` é acessível, nenhum modelo pode satisfazer $P_{\mathsf{error}}\to\mathsf{False}$, pelo que o sistema de CHCs é insatisfazível.
    * **Leitura do traço concreto ($w=4, B=10$).** A linha `system` mostra o estado antes do `havoc` ($n=0$ é livre); no passo seguinte (`do`), $n$ assume $9 = B_{\max}(4)$ e executa 3 iterações completas até `s` atingir $16 > 15$ na transição de `corpo2` para `error`.
    * **`BitVec` ($w=2,4$).** O mesmo invariante, com os quadrados avaliados em $2(w+2)+1$ bits (`ZeroExt`), satisfaz as 9/9 CHCs em `BitVec`, e o BMC produz os mesmos contra-exemplos de 5 e 11 estados para $B_{\max}+1$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Alínea 4: Terminação

    ## Função de ranking
    Usa-se $\rho(\mathsf{X}) = n - s$. A guarda do ciclo é $s\le n$, e cada iteração (`do → corpo1 → corpo2 → do`) faz
    $s' = s + (t+2)$. Tem de se provar que, em todo o estado acessível de `do` em que a guarda é verdadeira:

    1. $\rho(\mathsf{X}) \ge 0$;
    2. $\rho(\mathsf{X}') < \rho(\mathsf{X})$ depois de uma iteração.

    A verificação reaproveita o invariante $\mathsf{Inv}$ da alínea 3, que descreve os estados acessíveis de `do`:

    $$\mathsf{Inv}(\mathsf{X}) \land s\le n \;\to\; \rho(\mathsf{X})\ge 0$$
    $$\mathsf{Inv}(\mathsf{X}) \land s\le n \land \mathsf{T}_{\mathsf{corpo1}}(\mathsf{X},\mathsf{Y}) \land \mathsf{T}_{\mathsf{corpo2}}(\mathsf{Y},\mathsf{X}') \land s'\le 2^w-1 \;\to\; \rho(\mathsf{X}') < \rho(\mathsf{X})$$

    São duas cláusulas de Horn com $P_{\mathsf{do}}$ substituído pelo invariante. A condição $s'\le 2^w-1$ é a guarda
    `corpo2 → do`, porque uma iteração que acaba em `error` não volta ao ciclo.

    ## Porque é que isto garante a terminação
    O único ciclo do CFA é `do → corpo1 → corpo2 → do`, e `corpo1` e `corpo2` não têm ciclos próprios. Uma execução infinita
    passaria infinitas vezes por `do`, em estados $\mathsf{X}_0, \mathsf{X}_1, \dots$ acessíveis e com a guarda verdadeira.
    Pelas duas condições, $\rho(\mathsf{X}_i)$ seria uma sequência de **inteiros não negativos estritamente decrescente**,
    o que é impossível, porque $\rho(\mathsf{X}_0)$ só tem um número finito de valores abaixo de si. Logo o programa termina,
    em `stop` ou em `error`.

    ## Terminação para qualquer $B$
    O invariante da alínea 3 só vale para $B\le B_{\max}(w)$. Mas a terminação não depende de $B$: basta o invariante
    mais fraco $J \equiv 0 \le r \le s \land 1 \le s \le 2^w - 1 \land t = 2r + 1$, que dá $t\ge1$ e portanto $s' = s+t+2 > s$
    (os limites superiores $r \le s$ e $s \le 2^w - 1$ evitam *wrap-around* em `BitVec`). Verifica-se também que
    $J$ é indutivo em `do`, para $B=B_{\max}(w)+1$ e para $B=2^w$ (todos os *inputs*), em que o programa pode atingir `error`.
    """)


@app.cell
def _():
    def rho(cfa, S):
        if cfa.tipo == "Int":
            return S["n"] - S["s"]
        return z3.ZeroExt(1, S["n"]) - z3.ZeroExt(1, S["s"])

    def invariante_J(cfa, S):
        """Invariante mais fraco J ≡ 0 <= r <= s <= 2^w - 1 /\\ t = 2r + 1 /\\ s >= 1 (qualquer B)."""
        r, s, t = S["r"], S["s"], S["t"]
        return z3.And(
            cfa.le(cfa.val(0), r),
            cfa.le(r, s),
            cfa.le(s, cfa.L),
            t == cfa.val(2) * r + cfa.val(1),
            cfa.le(cfa.val(1), s),
        )

    def passo_iteracao(cfa, X, Y, Xp):
        """Lookahead de l=3 transições: uma iteração completa do -> corpo1 -> corpo2 -> do."""
        def inst(f, A, B):
            return z3.substitute(
                f,
                *zip(cfa.V, [A[k] for k in cfa.nomes]),
                *zip(cfa.Vp, [B[k] for k in cfa.nomes]),
            )

        return z3.And(
            cfa.sw(("do", "corpo1"), X),       # s <= n
            inst(cfa.T["corpo1"], X, Y),       # r_y = r + 1, t_y = t + 2
            cfa.sw(("corpo1", "corpo2"), Y),   # True
            inst(cfa.T["corpo2"], Y, Xp),      # s' = s_y + t_y
            cfa.sw(("corpo2", "do"), Xp),      # s' <= 2^w - 1
        )

    def valida_clausulas(clausulas):
        """Verifica com Z3 que cada fórmula (nome, fml) é válida (negação insatisfazível)."""
        resultados = []
        for nome, fml in clausulas:
            s = z3.Solver()
            s.set("timeout", 10_000)
            s.add(z3.Not(fml))
            resultados.append((nome, s.check() == z3.unsat))
        return resultados

    def verifica_indutivo_do(cfa, inv_fn):
        """Verifica iniciação (system -> do) e preservação (lookahead l=3) de `inv_fn` em `do`."""
        Y = {k: z3.Const(f"{k}_mid", cfa.sort) for k in cfa.nomes}
        init = z3.Implies(
            z3.And(cfa.T[cfa.init], cfa.sw(("system", "do"), cfa.Xp)),
            inv_fn(cfa, cfa.Xp),
        )
        passo = z3.Implies(
            z3.And(inv_fn(cfa, cfa.X), passo_iteracao(cfa, cfa.X, Y, cfa.Xp)),
            inv_fn(cfa, cfa.Xp),
        )
        return valida_clausulas([
            ("iniciacao: system -> do", init),
            ("preservacao: do -> corpo1 -> corpo2 -> do", passo),
        ])

    def verifica_terminacao(cfa, inv_fn):
        """Verifica as duas CHCs de ranking para um invariante `inv_fn` em `do`."""
        Y = {k: z3.Const(f"{k}_mid", cfa.sort) for k in cfa.nomes}
        c1 = z3.Implies(
            z3.And(inv_fn(cfa, cfa.X), cfa.sw(("do", "corpo1"), cfa.X)),
            rho(cfa, cfa.X) >= 0,
        )
        c2 = z3.Implies(
            z3.And(inv_fn(cfa, cfa.X), passo_iteracao(cfa, cfa.X, Y, cfa.Xp)),
            rho(cfa, cfa.Xp) < rho(cfa, cfa.X),
        )
        return valida_clausulas([
            ("nao-negativo: Inv /\\ s <= n -> rho(X) >= 0", c1),
            ("decrescimo: Inv /\\ iteracao -> rho(X') < rho(X)", c2),
        ])

    def chcs_terminacao_spacer(cfa):
        """Sistema de 4 CHCs (lookahead l=3) para o Spacer sintetizar P_do automaticamente."""
        P_do = z3.Function("P_do", *[cfa.sort] * len(cfa.nomes), z3.BoolSort())
        Y = {k: z3.Const(f"{k}_mid", cfa.sort) for k in cfa.nomes}
        Yv = [Y[k] for k in cfa.nomes]
        allv = cfa.V + Yv + cfa.Vp

        abertas = [
            z3.Implies(
                z3.And(cfa.T[cfa.init], cfa.sw(("system", "do"), cfa.Xp)),
                P_do(*cfa.Vp),
            ),
            z3.Implies(
                z3.And(P_do(*cfa.V), passo_iteracao(cfa, cfa.X, Y, cfa.Xp)),
                P_do(*cfa.Vp),
            ),
            z3.Implies(
                z3.And(P_do(*cfa.V), cfa.sw(("do", "corpo1"), cfa.X), rho(cfa, cfa.X) < 0),
                False,
            ),
            z3.Implies(
                z3.And(
                    P_do(*cfa.V),
                    passo_iteracao(cfa, cfa.X, Y, cfa.Xp),
                    rho(cfa, cfa.Xp) >= rho(cfa, cfa.X),
                ),
                False,
            ),
        ]
        nomes = [
            "iniciacao: system -> P_do(X')",
            "inducao (lookahead 3): P_do(X) /\\ iteracao -> P_do(X')",
            "nao-negativo: P_do(X) /\\ s <= n /\\ rho(X) < 0 -> False",
            "decrescimo: P_do(X) /\\ iteracao /\\ rho(X') >= rho(X) -> False",
        ]
        return {
            "cfa": cfa,
            "preds": {"do": P_do},
            "clausulas": [z3.ForAll(allv, c) for c in abertas],
            "clausulas_abertas": abertas,
            "vars": allv,
            "nomes": nomes,
        }

    def interp_pred_do(m, decl, args):
        """Extrai a fórmula de P_do do modelo do Spacer, tolerando FuncInterp sem else_value."""
        interp = m.get_interp(decl)
        if interp is None:
            return z3.BoolVal(False)
        if not isinstance(interp, z3.FuncInterp):
            return z3.simplify(interp)

        subs = [(z3.Var(j, args[j].sort()), args[j]) for j in range(len(args))]
        try:
            expr = z3.substitute(interp.else_value(), *subs)
        except z3.Z3Exception:
            expr = z3.BoolVal(False)

        for i in range(interp.num_entries() - 1, -1, -1):
            e = interp.entry(i)
            cond = z3.And([args[j] == e.arg_value(j) for j in range(len(args))])
            val = z3.substitute(e.value(), *subs)
            expr = z3.If(cond, val, expr)
        return z3.simplify(expr)

    def resolver_spacer_do(chcs, timeout=10_000):
        """Resolve o sistema de CHCs de terminação com o Spacer e devolve ('sat', {'do': fml})."""
        cfa = chcs["cfa"]
        P_do = chcs["preds"]["do"]
        s = z3.SolverFor("HORN")
        s.set("engine", "spacer")
        s.set("timeout", timeout)
        s.set("xform.inline_eager", False)
        s.set("xform.inline_linear", False)
        s.set("xform.slice", False)

        for c in chcs["clausulas"]:
            s.add(c)

        res = s.check()
        if res == z3.sat:
            return "sat", {"do": interp_pred_do(s.model(), P_do, cfa.V)}
        if res == z3.unsat:
            return "unsat", None
        return "unknown", s.reason_unknown()

    return (
        chcs_terminacao_spacer,
        invariante_J,
        resolver_spacer_do,
        verifica_indutivo_do,
        verifica_terminacao,
    )


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do código

    * **`rho(cfa, S)`:** calcula a função de *ranking* $\rho(\mathsf{X}) = n - s$. Em `BitVec`, aplica `ZeroExt(1, ...)` para acrescentar 1 bit de sinal, garantindo que a diferença $n - s$ é avaliada sem *wrap-around* e com comparações com sinal no Z3.
    * **`invariante_J(cfa, S)`:** codifica o invariante mais fraco $J \equiv 0 \le r \le s \land 1 \le s \le 2^w - 1 \land t = 2r + 1$, independente do limite $B$ (os limites superiores $r \le s$ e $s \le 2^w - 1$ evitam *wrap-around* em `BitVec` nos estados inalcançáveis).
    * **`passo_iteracao(cfa, X, Y, Xp)`:** compõe simbolicamente uma iteração completa do ciclo (`do → corpo1 → corpo2 → do`, *lookahead* de $l = 3$ transições), ligando o estado inicial $\mathsf{X}$, o estado intermédio $\mathsf{Y}$ à saída de `corpo1` e o estado final $\mathsf{X}'$ no regresso a `do` (incluindo a guarda $s' \le 2^w - 1$).
    * **`valida_clausulas(clausulas)`:** testa com o Z3 se cada implicação é válida, verificando se a respetiva negação é insatisfazível (`unsat`).
    * **`verifica_indutivo_do(cfa, inv_fn)`:** verifica que um invariante candidato `inv_fn` vale à entrada do ciclo (`system → do`) e é preservado após uma iteração completa (`do → corpo1 → corpo2 → do`).
    * **`verifica_terminacao(cfa, inv_fn)`:** substitui $P_{\mathsf{do}}$ por `inv_fn` nas duas cláusulas de Horn da terminação ($\rho(\mathsf{X}) \ge 0$ quando a guarda $s \le n$ vale e $\rho(\mathsf{X}') < \rho(\mathsf{X})$ após a iteração) e valida ambas com o Z3.
    * **`chcs_terminacao_spacer(cfa)`:** formula a mesma prova de terminação como um sistema de 4 cláusulas de Horn (iniciação, preservação no *lookahead*, não-negatividade e decréscimo estrito) para que o Spacer sintetize automaticamente o predicado indutivo $P_{\mathsf{do}}$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Testes da terminação
    """)


@app.cell
def _(
    B_max,
    CFA,
    chcs_terminacao_spacer,
    invariante_J,
    modelo_indutivo_seguro,
    resolver_spacer_do,
    verifica_indutivo_do,
    verifica_terminacao,
):
    def testar_alinea4():
        # 1. Terminação com o invariante Inv da Alínea 3 (B = B_max(w)), em Int e BitVec
        print("=== 1. Terminação com Inv da Alínea 3 (B = B_max) ===")
        for tipo, larguras in (("Int", (2, 4, 6, 8)), ("BitVec", (2, 4))):
            for w in larguras:
                cfa = CFA(w=w, B=B_max(w), tipo=tipo)
                inv_do_fml = modelo_indutivo_seguro(cfa)["do"]
                inv_fn = lambda c, S, f=inv_do_fml: z3.substitute(
                    f, *zip(c.V, [S[k] for k in c.nomes])
                )
                checks = verifica_terminacao(cfa, inv_fn)
                assert all(ok for _, ok in checks), (tipo, w, checks)
                print(f"{tipo:<6} w={w:>2}, B={B_max(w):<3} : {len(checks)}/{len(checks)} CHCs válidas")

        # 2. Terminação para qualquer B com o invariante mais fraco J (Int e BitVec)
        print("\n=== 2. Terminação para qualquer B com J (Int e BitVec) ===")
        for tipo, larguras in (("Int", (2, 4, 6, 8)), ("BitVec", (2, 4))):
            for w in larguras:
                for nome_B, B in (
                    ("B_max", B_max(w)),
                    ("B_max + 1", B_max(w) + 1),
                    ("2^w", 1 << w),
                ):
                    cfa = CFA(w=w, B=B, tipo=tipo)
                    ind_checks = verifica_indutivo_do(cfa, invariante_J)
                    term_checks = verifica_terminacao(cfa, invariante_J)
                    assert all(ok for _, ok in ind_checks + term_checks), (tipo, w, nome_B, ind_checks, term_checks)
                    print(
                        f"{tipo:<6} w={w:>2}, B={B:<4} ({nome_B:<9}) : "
                        f"J indutivo ({len(ind_checks)}/{len(ind_checks)}) | "
                        f"ranking ({len(term_checks)}/{len(term_checks)})"
                    )

        # 3. Síntese automática de P_do pelo Spacer com lookahead l = 3
        print("\n=== 3. Síntese automática de P_do via Spacer (CHCs + lookahead l=3) ===")
        for tipo, w, B in (
            ("BitVec", 4, B_max(4)),
            ("BitVec", 4, 1 << 4),
            ("Int", 8, B_max(8)),
            ("Int", 8, 1 << 8),
        ):
            cfa = CFA(w=w, B=B, tipo=tipo)
            res, mod = resolver_spacer_do(chcs_terminacao_spacer(cfa), timeout=10_000)
            assert res == "sat", (tipo, w, B, res, mod)
            print(f"{tipo:<6} w={w:>2}, B={B:<4} -> Spacer: {res} | P_do = {mod['do']}")

    testar_alinea4()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação dos testes

    1. **Terminação com $\mathsf{Inv}$ da Alínea 3 ($B = B_{\max}(w)$):** reaproveitando o invariante $\mathsf{Inv}$ de `modelo_indutivo_seguro`, o Z3 valida as 2/2 cláusulas de *ranking* em `Int` ($w \in \{2, 4, 6, 8\}$) e em `BitVec` ($w \in \{2, 4\}$), confirmando que $\rho(\mathsf{X}) = n - s \ge 0$ na entrada do ciclo e decresce estritamente a cada iteração.
    2. **Terminação para qualquer $B$ com $J$:** para os três regimes de entrada ($B_{\max}(w)$, $B_{\max}(w) + 1$ e $2^w$), tanto em `Int` ($w \le 8$) como em `BitVec` ($w \le 4$), o Z3 prova que $J$ é indutivo em `do` (2/2) e satisfaz as condições de *ranking* (2/2). Isto demonstra que o programa termina sempre, quer atinja `stop`, quer termine em `error`.
    3. **Síntese automática via Spacer (*lookahead* $l = 3$):** como a terminação depende apenas de relações lineares, o Spacer sintetiza um predicado indutivo $P_{\mathsf{do}}$ (`sat`) mesmo no domínio completo $B = 2^w$. Em `Int` encontra a condição $t \ge 1$ (`Not(t <= 0)`), que basta para garantir $s' = s + t + 2 > s$; em `BitVec` ($w=4$, 7 bits estendidos onde $127 \equiv -1 \pmod{128}$) sintetiza diretamente a condição modular de decréscimo estrito $\neg(\rho(\mathsf{X}) \le \rho(\mathsf{X}'))$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Extensão (Bónus): Escalabilidade para $w = 32$ e $w = 64$
    """)


@app.cell
def _(
    B_max,
    CFA,
    chcs_pre,
    invariante_J,
    modelo_indutivo_seguro,
    verifica_indutivo_do,
    verifica_modelo,
    verifica_terminacao,
):
    def testar_extra_32_64():
        print("=== Extra: Segurança, correção parcial e terminação para w = 32 e w = 64 ===")
        for w in (32, 64):
            bmax = B_max(w)

            # 1. Segurança + correção parcial + terminação com Inv (Int)
            cfa_int = CFA(w=w, B=bmax, tipo="Int")
            checks_seg = verifica_modelo(chcs_pre(cfa_int), modelo_indutivo_seguro(cfa_int))
            assert all(ok for _, ok in checks_seg), (w, checks_seg)

            inv_do = modelo_indutivo_seguro(cfa_int)["do"]
            inv_fn = lambda c, S, f=inv_do: z3.substitute(f, *zip(c.V, [S[k] for k in c.nomes]))
            checks_term = verifica_terminacao(cfa_int, inv_fn)
            assert all(ok for _, ok in checks_term), (w, checks_term)

            # 2. Terminação para qualquer B (incluindo B = 2^w) em Int e BitVec
            for tipo in ("Int", "BitVec"):
                cfa_all = CFA(w=w, B=1 << w, tipo=tipo)
                ind_j = verifica_indutivo_do(cfa_all, invariante_J)
                term_j = verifica_terminacao(cfa_all, invariante_J)
                assert all(ok for _, ok in ind_j + term_j), (w, tipo, ind_j, term_j)

            print(
                f"w={w:>2}: B_max={bmax} -> "
                f"CHCs ({len(checks_seg)}/{len(checks_seg)}) | "
                f"ranking Inv ({len(checks_term)}/{len(checks_term)}) | "
                f"terminação J em B=2^{w} (Int e BitVec: OK)"
            )

    testar_extra_32_64()


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Explicação do teste bónus ($w = 32$ e $w = 64$)

    - **Escalabilidade por indução:** ao contrário da execução exaustiva ou do *Bounded Model Checking* (inviáveis para $2^{32}$ ou $2^{64}$ *inputs* e até $2^{32}-1$ iterações), a verificação de invariantes indutivos no Z3 reduz-se a implicações de um passo e escala de imediato para larguras de máquina reais:
      - Para $w = 32$: $B_{\max}(32) = (2^{16} - 1)^2 = 4\,294\,836\,225$.
      - Para $w = 64$: $B_{\max}(64) = (2^{32} - 1)^2 = 18\,446\,744\,065\,119\,617\,025$.
    - **Propriedades validadas:** em `Int`, o Z3 confirma as 9/9 CHCs de segurança e correção parcial (`verifica_modelo`) e as 2/2 cláusulas de *ranking* com $\mathsf{Inv}$; além disso, valida a indutividade e o decréscimo estrito de $J$ no domínio completo ($B = 2^{32}$ e $B = 2^{64}$) tanto em `Int` como em `BitVec` (vetores de 34 e 66 bits, respetivamente).
    - **O que limita cada abordagem:**
      - **Execução direta e BMC:** limitados pelo número de *inputs* ($2^w$) e pela profundidade do contra-exemplo ($2^{w/2}-1$ iterações até `error`).
      - **Spacer:** limitado pelo crescimento do espaço de estados em `BitVec` e pela não-linearidade da pós-condição $\varphi$ em `Int`.
      - **Invariante em `BitVec`:** limitado pelo *bit-blasting* das multiplicações quadráticas em $2(w+2)+1$ bits ($69$ e $133$ bits), razão pela qual apenas a terminação linear (com $J$) escala em `BitVec` até $w = 64$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ---

    # Registo de Utilização de LLM

    * **Claude:** usado para estruturar a resolução por fases e resolver erros simples, maioritariamente de sintaxe, durante a resolução do exercício.
    * **Gemini:** usado após a resolução de cada alínea para validar os resultados, rever a análise escrita, corrigir pequenos detalhes e estruturar tanto os testes para as várias alíneas como para o teste da extensão extra de $w = 32$ e $w = 64$.
    """)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## Links:
    * **Gemini:** https://share.gemini.google/OBXJ15PvvPUf
    """)


if __name__ == "__main__":
    app.run()

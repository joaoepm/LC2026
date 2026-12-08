# /// script
# dependencies = ["marimo", "z3-solver"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.25.0"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo

    from z3 import (
        Bool, And, Or, Not, Solver, sat, unsat, is_true,
        Int, substitute, Implies, BoolSort, FreshInt,
        Function, SolverFor, simplify, ForAll
    )

    from z3.z3util import get_vars
    import z3
    import time
    import pandas as pd

    import pdr_lia_lib

    CFA = pdr_lia_lib.CFA
    PDR = pdr_lia_lib.PDR
    Limite = pdr_lia_lib.Limite


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `anel(N, regenera=False)` — o SFOTS (R1, alínea 1)

    Uma função que devolve o SFOTS $\Sigma = \langle \mathsf{X}, \mathsf{I}, \mathsf{T}, \mathsf{E}\rangle$
    do anel com $N$ processos. O resultado deve dar acesso a:

    - o vetor de variáveis de estado $\mathsf{X}$ e o vetor $\mathsf{X}'$ dos seus "clones";
    - os predicados $\mathsf{I}(\mathsf{X})$ e $\mathsf{E}(\mathsf{X})$;
    - a relação de transição $\mathsf{T}(\mathsf{X},\mathsf{X}')$.

    Deve também ser possível instanciar estes predicados sobre outras
    cópias das variáveis (por exemplo $\mathsf{X}_0,\dots,\mathsf{X}_k$),
    porque o BMC, a $k$-indução e o algoritmo de interpolantes precisam
    delas. Com `regenera=True` a relação de transição inclui a regra
    **regenerar**.
    """)
    return


@app.function
def anel(N, regenera=False):
    assert N >= 2

    def declare(i):
        s = {}

        for k in range(N):
            s[f'w{k}'] = Bool(f'w{k}_{i}')
            s[f'c{k}'] = Bool(f'c{k}_{i}')
            s[f't{k}'] = Bool(f't{k}_{i}')

        return s

    def init(s):
        return And(
            And([
            And(Not(s[f'w{k}']), Not(s[f'c{k}']))
            for k in range(N)
        ]),
        s['t0'],
        And([
            Not(s[f't{k}'])
            for k in range(1, N)
        ])
    )

    def error(s):
        return Or([
            And(s[f'c{i}'], s[f'c{j}'])
            for i in range(N)
            for j in range(i + 1, N)
        ])

    def trans(s, t):
        return Or(
            [
            # 1. Pedir
            And(
                Not(s[f'w{i}']),
                Not(s[f'c{i}']),
                t[f'w{i}'],
                And([
                    t[nome] == s[nome]
                    for nome in s
                    if nome != f'w{i}'
                ])
            )
            for i in range(N)
        ] +
        [
            # 2. Entrar
            And(
                s[f'w{i}'],
                s[f't{i}'],
                Not(t[f'w{i}']),
                t[f'c{i}'],
                And([
                    t[nome] == s[nome]
                    for nome in s
                    if nome not in (f'w{i}', f'c{i}')
                ])
            )
            for i in range(N)
        ] +
        [
            # 3. Sair
            And(
                s[f'c{i}'],
                Not(t[f'c{i}']),
                Not(t[f't{i}']),
                t[f't{(i + 1) % N}'],
                And([
                    t[nome] == s[nome]
                    for nome in s
                    if nome not in (f'c{i}', f't{i}', f't{(i + 1) % N}')
                ])
            )
            for i in range(N)
        ] +
        [
            # 4. Passar o testemunho
            And(
                Not(s[f'w{i}']),
                Not(s[f'c{i}']),
                s[f't{i}'],
                Not(t[f't{i}']),
                t[f't{(i + 1) % N}'],
                And([
                    t[nome] == s[nome]
                    for nome in s
                    if nome not in (f't{i}', f't{(i + 1) % N}')
                ])
            )
            for i in range(N)
        ] +
        ([
            # 5. Regenerar
            And(
                s[f'w{i}'],
                Not(s[f't{i}']),
                t[f't{i}'],
                And([
                    t[nome] == s[nome]
                    for nome in s
                    if nome != f't{i}'
                ])
            )
            for i in range(N)
        ] if regenera else [])
    )
       

    # Criar as duas primeiras cópias: estado atual e estado seguinte
    x = declare(0)
    xp = declare(1)

    return {
        'N': N,
        'regenera': regenera,
        'X': list(x.values()),
        'Xp': list(xp.values()),
        'x': x,
        'xp': xp,
        'I': init,
        'E': error,
        'T': trans,
        'declare': declare
    }


@app.cell
def _():
    #gerado com AI
    s = anel(3)

    solver = Solver()
    solver.add(s['I'](s['x']))
    print(solver.check())
    return (s,)


@app.cell
def _(s):
    #gerado com AI
    solver2 = Solver()
    solver2.add(s['I'](s['x']))
    solver2.add(s['E'](s['x']))
    print(solver2.check())
    return


@app.cell
def _(s):
    #gerado com AI
    solver3 = Solver()
    solver3.add(s['I'](s['x']))
    solver3.add(s['T'](s['x'], s['xp']))
    solver3.add(s['xp']['w1'])
    print(solver3.check())
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `k_inducao(S, k)` — $k$-indução (R2, alínea 2)

    Devolve o resultado do caso base e do passo indutivo para o SFOTS `S`.
    Quando o passo indutivo falha, devolve também o contra-exemplo, isto é,
    a sequência de $k+1$ estados. O notebook deve mostrar esse
    contra-exemplo de forma legível e explicar por que não é acessível a
    partir de $\mathsf{I}$.
    """)
    return


@app.function
def k_inducao(S, k):
    assert k >= 1

    def inv(s):
        return Not(S['E'](s))

    # Caso base
    solver = Solver()
    states = [S['declare'](f"base_{i}") for i in range(k)]

    base = [S['I'](states[0])]

    for i in range(k - 1):
        base.append(S['T'](states[i], states[i + 1]))

    base.append(Or([Not(inv(s)) for s in states]))

    solver.add(And(base))
    caso_base = solver.check()

    cex_base = None

    print("Caso base:", caso_base)

    if caso_base == sat:
        modelo = solver.model()
        cex_base = []

        for estado in states:
            valores = {
                nome: is_true(
                    modelo.eval(var, model_completion=True)
                )
                for nome, var in estado.items()
            }
            cex_base.append(valores)

        return {
            'caso_base': caso_base,
            'passo_indutivo': None,
            'safe': False,
            'contraexemplo': cex_base
        }

    # Passo indutivo
    solver = Solver()
    states = [S['declare'](f"passo_{i}") for i in range(k + 1)]

    inductive = []

    for i in range(k):
        inductive.append(inv(states[i]))

    for i in range(k):
        inductive.append(S['T'](states[i], states[i + 1]))

    inductive.append(Not(inv(states[k])))

    solver.add(And(inductive))
    passo_indutivo = solver.check()

    print("Passo indutivo:", passo_indutivo)

    contraexemplo = None

    if passo_indutivo == sat:
        modelo = solver.model()
        contraexemplo = []

        for i, estado in enumerate(states):
            valores = {
                nome: is_true(
                    modelo.eval(var, model_completion=True)
                )
                for nome, var in estado.items()
            }

            contraexemplo.append(valores)

            print(f"\nEstado {i}:")
            for processo in range(S['N']):
                print(
                    f"  Processo {processo}: "
                    f"w={valores[f'w{processo}']}, "
                    f"c={valores[f'c{processo}']}, "
                    f"t={valores[f't{processo}']}"
                )

        primeiro_estado_inicial = is_true(
            modelo.eval(
                S['I'](states[0]),
                model_completion=True
            )
        )

        print(
            "\nO primeiro estado do contraexemplo é inicial?",
            primeiro_estado_inicial
        )

    return {
        'caso_base': caso_base,
        'passo_indutivo': passo_indutivo,
        'safe': caso_base == unsat and passo_indutivo == unsat,
        'contraexemplo': contraexemplo
    }


@app.cell
def _():
    #gerado com AI
    for N1 in [2, 3, 4]:
        for k in [1, 2, 3]:
            S_2 = anel(N1)
            r = k_inducao(S_2, k)

            print(
                f"N={N1}, k={k}: "
                f"safe={r['safe']}"
            )
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### PDR e interpolantes (R3, alínea 3)

    - **PDR.** Usa o `PDR` de `pdr_lia.py`, sem o reimplementar. Esse código
      trabalha com variáveis inteiras e com CFAs. Cabe-te construir a
      tradução do teu SFOTS para esse formato e justificá-la.
    - **Interpolantes e invariantes.** Uma função `itp_mc(S, ...)` que
      implementa o algoritmo da 1ª parte do Capítulo 4, incluindo a rotina
      de procura do majorante. Os interpolantes são calculados com a função
      `interpolate` (CHCs/Spacer) da 3ª parte. A função devolve `safe`,
      com o invariante, ou `unsafe`, com o par de índices $(n,m)$ em que a
      insegurança foi detetada.
    - **Verificação independente.** Uma função `e_invariante(S, inv)` que
      verifica, sem recorrer a nenhum dos algoritmos acima, que `inv` é um
      invariante indutivo que separa $\mathsf{I}$ de $\mathsf{E}$. São três
      testes de insatisfazibilidade:
      $\mathsf{I}\land\neg\mathsf{inv}$,
      $\mathsf{inv}\land\mathsf{T}\land\neg\mathsf{inv}'$ e
      $\mathsf{inv}\land\mathsf{E}$.
    """)
    return


@app.function
def anel_cfa(N, regenera=False):
    assert N >= 2

    nomes = (
        [f'w{i}' for i in range(N)] +
        [f'c{i}' for i in range(N)] +
        [f't{i}' for i in range(N)]
    )

    x = {nome: z3.Int(nome) for nome in nomes}
    xp = {nome: z3.Int(nome + "'") for nome in nomes}

    # Estado inicial
    def init(s):
        condicoes = (
            [s[f'w{i}'] == 0 for i in range(N)] +
            [s[f'c{i}'] == 0 for i in range(N)] +
            [s['t0'] == 1] +
            [s[f't{i}'] == 0 for i in range(1, N)]
        )
        return z3.And(condicoes)

    # Estado de erro: dois processos na secção crítica
    def error(s):
        return z3.Or([
            z3.And(s[f'c{i}'] == 1, s[f'c{j}'] == 1)
            for i in range(N)
            for j in range(i + 1, N)
        ])

    # Constrói um ramo de transição
    def ramo(guarda, atualizacoes):
        condicoes = [guarda]

        # Atualizações das variáveis alteradas
        condicoes += [
            xp[nome] == valor
            for nome, valor in atualizacoes.items()
        ]

        # As restantes variáveis mantêm o valor
        condicoes += [
            xp[nome] == x[nome]
            for nome in nomes
            if nome not in atualizacoes
        ]

        # Domínio: todas as variáveis seguintes são 0 ou 1
        condicoes += [
            xp[nome] >= 0 for nome in nomes
        ]
        condicoes += [
            xp[nome] <= 1 for nome in nomes
        ]

        return z3.And(condicoes)

    # Construção das transições
    transicoes = []

    for i in range(N):

        # 1. Pedir para entrar
        transicoes.append(
            ramo(
                z3.And(x[f'w{i}'] == 0, x[f'c{i}'] == 0),
                {f'w{i}': 1}
            )
        )

        # 2. Entrar na secção crítica
        transicoes.append(
            ramo(
                z3.And(x[f'w{i}'] == 1, x[f't{i}'] == 1),
                {
                    f'w{i}': 0,
                    f'c{i}': 1
                }
            )
        )

        # 3. Sair da secção crítica e passar o testemunho
        seguinte = (i + 1) % N

        transicoes.append(
            ramo(
                x[f'c{i}'] == 1,
                {
                    f'c{i}': 0,
                    f't{i}': 0,
                    f't{seguinte}': 1
                }
            )
        )

        # 4. Passar o testemunho sem entrar na secção crítica
        transicoes.append(
            ramo(
                z3.And(
                    x[f'w{i}'] == 0,
                    x[f'c{i}'] == 0,
                    x[f't{i}'] == 1
                ),
                {
                    f't{i}': 0,
                    f't{seguinte}': 1
                }
            )
        )

        # 5. Regenerar testemunho
        if regenera:
            transicoes.append(
                ramo(
                    z3.And(
                        x[f'w{i}'] == 1,
                        x[f't{i}'] == 0
                    ),
                    {f't{i}': 1}
                )
            )

    T = z3.Or(transicoes)

    # system -> do: estado inicial
    system_do = z3.And(
        init(xp),
        *[xp[nome] >= 0 for nome in nomes],
        *[xp[nome] <= 1 for nome in nomes]
    )

    # do -> do: executar uma transição
    do_do = T

    # do -> error: verificar se o estado atual é de erro
    identidade = z3.And([
        xp[nome] == x[nome] for nome in nomes
    ])

    do_error = z3.And(
        identidade,
        error(xp),
        *[xp[nome] >= 0 for nome in nomes],
        *[xp[nome] <= 1 for nome in nomes]
    )

    ramos = {
        ("system", "do"): system_do,
        ("do", "do"): do_do,
        ("do", "error"): do_error
    }

    return CFA(
        nomes,
        ramos,
        programa="Protocolo de exclusao mutua num anel"
    )


@app.cell
def _():

    S_3 = anel_cfa(2)

    pdr = PDR(S_3)

    resultado_3, invariante = pdr.resolve()

    print("Resultado:", resultado_3)
    print("Invariante:", invariante)
    print("Número de passos:", pdr.passos)
    print("Número de registos:", len(pdr.log))
    return


@app.function
def pdr_inv_bool(N, regenera, inv_cfa):
    S = anel(N, regenera)
    f = inv_cfa['do']
    return z3.substitute(
        f, *[(z3.Int(nome), z3.If(S['x'][nome], 1, 0)) for nome in S['x']]
    )


@app.cell
def _(e_invariante):
    _S = anel(2, regenera=False)
    _pdr = PDR(anel_cfa(2), max_N=30, max_passos=3000)
    _res, _inv = _pdr.resolve()
    print("PDR N=2 seguro:", _res, "| frames:", _pdr.N, "| obrigações:", _pdr.passos)
    if _res == "sat":
        _inv_bool = pdr_inv_bool(2, False, _inv)
        print("Invariante (local do):", _inv['do'])
        print("e_invariante:", e_invariante(_S, _inv_bool))
    return


@app.cell
def _():
    _pdr = PDR(anel_cfa(2, regenera=True), max_N=30, max_passos=3000)
    _res, _cam = _pdr.resolve()
    print("PDR N=2 com regeneração:", _res)
    print("Caminho no CFA:", _cam)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    Chat de Ai usada ate aqui: https://chatgpt.com/share/6b18512b-cee0-83eb-8011-87d3e5be0021
    """)
    return


@app.cell
def _():
    def interpolant(A, B):
        solver = z3.Solver()
        solver.add(A, B)

        if solver.check() != z3.unsat:
            return None

        vars_A = get_vars(A)
        vars_B = get_vars(B)

        ids_B = {v.get_id() for v in vars_B}

        eliminar = [
            v for v in vars_A
            if v.get_id() not in ids_B
        ]

        formula = z3.Exists(eliminar, A) if eliminar else A

        resultado = z3.Then(
            'simplify', 'qe', 'simplify'
        )(formula)

        return z3.simplify(resultado.as_expr())


    def is_sat(f):
        s = z3.Solver()
        s.add(f)
        return s.check() == z3.sat

    def is_unsat(f):
        s = z3.Solver()
        s.add(f)
        return s.check() == z3.unsat

    def is_valid(f):
        return is_unsat(z3.Not(f))

    def genState(vars, prefix, k):
        return {
            name: z3.Const(
                f'{prefix}_{k}_{name}',
                var.sort()
            )
            for name, var in vars.items()
        }

    def rename(f, old, new):
        substitutions = [
            (old[name], new[name])
            for name in old
        ]
        return z3.substitute(f, *substitutions)

    def same(state1, state2):
        return z3.And(*[
            state1[name] == state2[name]
            for name in state1
        ])

    def invert(f):
        def b(u, v):
            return f(v, u)
        return b

    def forward(vars, init, trans, n):
        steps = [
            genState(vars, 'r', k)
            for k in range(n + 1)
        ]

        R = z3.And(
            init(steps[0]),
            *[
                trans(steps[k], steps[k + 1])
                for k in range(n)
            ]
        )

        return R, steps

    def backward(vars, err, back, m):
        steps = [
            genState(vars, 'u', k)
            for k in range(m + 1)
        ]

        U = z3.And(
            err(steps[0]),
            *[
                back(steps[k], steps[k + 1])
                for k in range(m)
            ]
        )

        return U, steps


    return (
        backward,
        forward,
        genState,
        interpolant,
        invert,
        is_sat,
        is_unsat,
        is_valid,
        rename,
        same,
    )


@app.cell
def _(backward, genState, invert, is_unsat, rename):
    def find_majorant(S, C, n, m, interp, max_iter=10):
        V, T = S['x'], S['T']
        U, us = backward(V, S['E'], invert(T), m)
        y, prev = us[-1], genState(V, 'p', 0)
        Sm = C
        for k in range(max_iter):
            A = z3.And(rename(Sm, y, prev), T(prev, y))
            if not is_unsat(z3.And(A, U)): return None
            Cs = interp(A, U)
            if Cs is None: return None
            if is_unsat(z3.And(Cs, z3.Not(Sm))): return Sm   # em variáveis y
            Sm = z3.simplify(z3.Or(Sm, Cs))
        return None

    return (find_majorant,)


@app.function
def counterexample(V, rs, us):
    solver = z3.Solver()
    solver.add(V)

    if solver.check() != z3.sat:
        return None

    model = solver.model()

    path = rs + list(reversed(us[:-1]))

    return [
        {
            name: model.eval(
                state[name],
                model_completion=True
            )
            for name in state
        }
        for state in path
    ]


@app.cell
def _(is_unsat):
    def e_invariante(S, inv):
        b = S['x']
        a0 = S['declare']('inv_a')
        a1 = S['declare']('inv_b')

        def em(f, st):
            return z3.substitute(f, *[(b[n], st[n]) for n in b])

        testes = {
            'I => inv': is_unsat(z3.And(S['I'](a0), z3.Not(em(inv, a0)))),
            'inv indutivo': is_unsat(z3.And(em(inv, a0), S['T'](a0, a1),
                                            z3.Not(em(inv, a1)))),
            'inv & E unsat': is_unsat(z3.And(inv, S['E'](b))),
        }
        return all(testes.values()), testes

    return (e_invariante,)


@app.cell
def _():
    def tem_quantificadores(f):
        if z3.is_quantifier(f):
            return True
        return z3.is_app(f) and any(tem_quantificadores(c) for c in f.children())

    def sem_quantificadores(f, timeout=10_000):
        if not tem_quantificadores(f):
            return z3.simplify(f)
        g = z3.Goal()
        g.add(f)
        t = z3.TryFor(z3.OrElse(z3.Then("qe2", "ctx-solver-simplify"),
                                z3.Then("qe", "ctx-solver-simplify"),
                                z3.Tactic("skip")), timeout)
        return z3.simplify(z3.Or([z3.And(*sg) for sg in t(g)]))

    return (sem_quantificadores,)


@app.cell
def _(e_invariante, itp_mc):
    _S = anel(2, regenera=False)
    for _metodo in ("qe", "spacer"):
        _res, _dado, _info = itp_mc(_S, metodo=_metodo)
        print(f"[{_metodo}] resultado: {_res} | pares (n,m): {_info['pares']}")
        if _res == "safe":
            print("   invariante:", _dado)
            print("   e_invariante:", e_invariante(_S, _dado))
    return


@app.function
def solve_horn(chc, pp=False, q3=False, max_unfold=10, verbosity=0):
    z3.set_param(verbose=verbosity)

    s = z3.SolverFor('HORN')
    s.set('engine', 'spacer')
    s.set('spacer.order_children', 2)

    if not pp:
        s.set('xform.inline_eager', False)
        s.set('xform.inline_linear', False)
        s.set('xform.slice', False)

    if max_unfold > 0:
        s.set('spacer.max_level', max_unfold)

    if q3:
        s.set('spacer.ground_pobs', False)
        s.set('spacer.q3.use_qgen', True)

    s.add(chc)
    res = s.check()

    print("Resultado Spacer:", res)

    if res == z3.unknown:
        print("Razão:", s.reason_unknown())

    answer = None

    if res == z3.sat:
        answer = s.model()

    return res, answer


@app.function
def free_arith_vars(fml):
    seen = set([])
    vars = set([])

    int_sort = z3.IntSort()
    real_sort = z3.RealSort()
    bool_sort = z3.BoolSort()

    def fv(seen, vars, f):
        if f.get_id() in seen:
            return

        seen.add(f.get_id())

        if z3.is_const(f) and f.decl().kind() == z3.Z3_OP_UNINTERPRETED:
            if f.sort() in (int_sort, real_sort, bool_sort):
                vars.add(f)
        else:
            for child in f.children():
                fv(seen, vars, child)

    fv(seen, vars, fml)

    return vars


@app.cell
def _(sem_quantificadores):
    def interpolate(A, B, timeout=20000):
        As, Bs = free_arith_vars(A), free_arith_vars(B)
        comuns = sorted(As & Bs, key=str)
        Itp = z3.Function("Itp", *([v.sort() for v in comuns] + [z3.BoolSort()]))
        C = Itp(*comuns)
        s = z3.SolverFor("HORN"); s.set("timeout", timeout)
        s.add(z3.ForAll(list(As), z3.Implies(A, C)),
              z3.ForAll(list(Bs), z3.Implies(z3.And(C, B), z3.BoolVal(False))))
        if s.check() != z3.sat:
            return None
        return sem_quantificadores(s.model().eval(C)) 

    return (interpolate,)


@app.cell
def _(interpolate):
    x = z3.Int('x')
    y = z3.Int('y')

    A = z3.And(x > 5, y == x)
    B = y <= 5

    I = interpolate(A, B)

    print("Interpolante:", I)

    s2 = z3.Solver()
    s2.add(A, z3.Not(I))
    print("A implica I:", s2.check() == z3.unsat)

    s3 = z3.Solver()
    s3.add(I, B)
    print("I e B são incompatíveis:", s3.check() == z3.unsat)
    return


@app.cell
def _(backward, forward, interpolate, invert, is_unsat, is_valid, same):
    S = anel(2, regenera=False)

    vars = S['x']
    init = S['I']
    trans = S['T']
    err = S['E']

    R, rs = forward(vars, init, trans, 1)
    U, us = backward(vars, err, invert(trans), 1)

    x1 = rs[-1]
    y1 = us[-1]

    A1 = z3.And(R, same(x1, y1))

    print("A e U são incompatíveis:", is_unsat(z3.And(A1, U)))

    I1 = interpolate(A1, U)

    print("Interpolante:", I1)

    if I1 is not None:
        print("A implica I:", is_valid(z3.Implies(A1, I1)))
        print("I e U são incompatíveis:", is_unsat(z3.And(I1, U)))
    return


@app.cell
def _(
    backward,
    e_invariante,
    find_majorant,
    forward,
    interpolant,
    interpolate,
    invert,
    is_sat,
    rename,
    same,
):
    def itp_mc(S, max_iter=30, max_maj=10, estrategia='alternada',
               metodo='spacer', limite_s=None):
        t0 = time.time()
        V, init, trans, err = S['x'], S['I'], S['T'], S['E']
        interp = interpolate if metodo == 'spacer' else interpolant
        back = invert(trans)
        info = {'pares': []}
        if is_sat(z3.And(init(V), err(V))):
            return 'unsafe', (0, 0), info
        n = m = 0
        for it in range(max_iter):
            if limite_s and time.time() - t0 > limite_s:
                break
            info['pares'].append((n, m))
            R, rs = forward(V, init, trans, n)
            U, us = backward(V, err, back, m)
            x, y = rs[-1], us[-1]
            A = z3.And(R, same(x, y))
            if is_sat(z3.And(A, U)):
                return 'unsafe', (n, m), info
            C = interp(A, U)
            if C is None:
                break
            if e_invariante(S, rename(C, y, V))[0]:
                return 'safe', rename(C, y, V), info
            Sm = find_majorant(S, C, n, m, interp, max_maj)
            if Sm is not None and e_invariante(S, rename(Sm, y, V))[0]:
                return 'safe', rename(Sm, y, V), info
            if estrategia == 'n' or (estrategia == 'alternada' and it % 2 == 0):
                n += 1
            else:
                m += 1
        return 'unknown', (n, m), info

    return (itp_mc,)


@app.cell
def _(itp_mc):
    S3_3 = anel(2, regenera=False)

    resultado3_3, invariante3_3, info3_3 = itp_mc(S3_3)

    print("Resultado:", resultado3_3)
    print("Invariante:", invariante3_3)
    print("Informação:", info3_3)
    print("Pares (n,m):", info3_3['pares'])
    print("Número de pares:", len(info3_3['pares']))
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `bmc(S, K)` — traço de erro (R4, alínea 4)

    Devolve o traço mais curto, de comprimento $\le K$, de um estado inicial
    até um estado de erro, ou `None` se não existir. O traço deve ser
    apresentado indicando, em cada passo, **qual a regra** e **qual o
    processo** que se moveram.
    """)
    return


@app.function
def identificar_regra(S, estado_atual, estado_seguinte, model):
    
    N = S['N']
    s = estado_atual
    t = estado_seguinte

    regras = []

    for i in range(N):
        cond = z3.And(
            z3.Not(s[f'w{i}']),
            z3.Not(s[f'c{i}']),
            t[f'w{i}'],
            *[t[nome] == s[nome] for nome in s if nome != f'w{i}'])

        if z3.is_true(model.eval(cond)):
            regras.append(("Pedir", i))

        cond = z3.And(
            s[f'w{i}'],
            s[f't{i}'],
            z3.Not(t[f'w{i}']),
            t[f'c{i}'],
            *[t[nome] == s[nome] for nome in s if nome not in (f'w{i}', f'c{i}')])

        if z3.is_true(model.eval(cond)):
            regras.append(("Entrar", i))

        cond = z3.And(
            s[f'c{i}'],
            z3.Not(t[f'c{i}']),
            z3.Not(t[f't{i}']),
            t[f't{(i + 1) % N}'],
            *[t[nome] == s[nome] for nome in s if nome not in (f'c{i}', f't{i}', f't{(i + 1) % N}')])

        if z3.is_true(model.eval(cond)):
            regras.append(("Sair", i))

        cond = z3.And(
            z3.Not(s[f'w{i}']),
            z3.Not(s[f'c{i}']),
            s[f't{i}'],
            z3.Not(t[f't{i}']),
            t[f't{(i + 1) % N}'],
            *[t[nome] == s[nome] for nome in s if nome not in (f't{i}', f't{(i + 1) % N}')])

        if z3.is_true(model.eval(cond)):
            regras.append(("Passar", i))

        if S['regenera']:
            cond = z3.And(
                s[f'w{i}'],
                z3.Not(s[f't{i}']),
                t[f't{i}'],
                *[t[nome] == s[nome] for nome in s if nome != f't{i}'])
            
            if z3.is_true(model.eval(cond)):
                regras.append(("Regenerar", i))

    return regras


@app.cell
def _(genState):
    def bmc(S, K):
        vars = S['x']
        init = S['I']
        trans = S['T']
        err = S['E']

        for k in range(K + 1):

            solver = z3.Solver()

            states = [genState(vars, 'bmc', i) for i in range(k + 1)]

            constraints = [init(states[0])]

            for i in range(k):
                constraints.append(trans(states[i], states[i + 1]))

            constraints.append(err(states[-1]))

            solver.add(z3.And(*constraints))

            if solver.check() == z3.sat:
                model = solver.model()

                print(f"Contraexemplo encontrado com {k} transições.")

                for i, state in enumerate(states):
                    print(f"\nEstado {i}:")

                    for nome in vars:
                        valor = model.eval(state[nome])
                        print(f"  {nome} = {valor}")

                print("\nRegras executadas:")

                for i in range(k):
                    regras = identificar_regra(
                        S, states[i], states[i + 1], model
                    )

                    if regras:
                        for regra, processo in regras:
                            print(
                                f"  Passo {i}: {regra}, "
                                f"processo {processo}"
                            )
                    else:
                        print(f"  Passo {i}: regra não identificada")

                return model

        print(f"Nenhum contraexemplo encontrado até {K} transições.")
        return None

    return (bmc,)


@app.cell
def _(bmc):
    Steste_bmc = anel(2, regenera=False)

    resultado_bmc = bmc(Steste_bmc, 10)
    return (Steste_bmc,)


@app.cell
def _(Steste_bmc, bmc):
    resultado_bmc2 = bmc(Steste_bmc, 30)
    return


@app.cell
def _(bmc):
    Steste_bmc3 = anel(2, regenera=True)

    resultado_bmc3 = bmc(Steste_bmc3, 30)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Comparação (R5, alínea 5)

    Uma tabela, com $N = 2, 3, 4, \dots$, que regista para cada algoritmo:

    - o resultado;
    - o tempo de execução;
    - o número de iterações (frames do PDR, pares $(n,m)$ do algoritmo de
      interpolantes);
    - a dimensão do invariante (por exemplo, o número de lemas ou de
      cláusulas).

    A tabela inclui a versão segura e a variante com regeneração.
    """)
    return


@app.function
def executar_pdr(N, regenera=False):
    S = anel_cfa(N, regenera=regenera)

    inicio = time.perf_counter()

    pdr = PDR(S)
    resultado, invariante = pdr.resolve()

    tempo = time.perf_counter() - inicio

    return {
        "Algoritmo": "PDR",
        "N": N,
        "Regeneração": regenera,
        "Resultado": str(resultado),
        "Tempo (s)": round(tempo, 4),
        "Iterações": pdr.passos,
        "Registos": len(pdr.log),
        "Invariante": str(invariante)
    }


@app.cell
def _(itp_mc):
    def executar_itp_mc(N, regenera=False):
        S = anel(N, regenera=regenera)

        inicio = time.perf_counter()

        resultado, invariante, info = itp_mc(S)

        tempo = time.perf_counter() - inicio

        pares = info.get("pares", [])

        if invariante is None:
            dimensao = None
        elif z3.is_and(invariante):
            dimensao = len(invariante.children())
        else:
            dimensao = 1

        return {
            "Algoritmo": "IMC",
            "N": N,
            "Regeneração": regenera,
            "Resultado": str(resultado),
            "Tempo (s)": round(tempo, 4),
            "Iterações": len(pares),
            "Dimensão": dimensao,
            "Pares (n,m)": pares
        }

    return (executar_itp_mc,)


@app.cell
def _(executar_itp_mc):

    resultados_R5 = []

    testes = [
        (N, regenera)
        for N in [2, 3, 4]
        for regenera in [False, True]
    ]

    for N, regenera in testes:

        print(f"\n===== N={N} | Regeneração={regenera} =====")

        # PDR
        try:
            print("A executar PDR...")

            resultado = executar_pdr(N, regenera)
            resultados_R5.append(resultado)

            print(
                f"PDR: {resultado['Resultado']} "
                f"| {resultado['Tempo (s)']} s"
            )

        except Exception as e:
            print("Erro no PDR:", e)

            resultados_R5.append({
                "Algoritmo": "PDR",
                "N": N,
                "Regeneração": regenera,
                "Resultado": "Erro",
                "Tempo (s)": None,
                "Iterações": None,
                "Dimensão": None,
                "Erro": str(e)
            })

        # IMC
        try:
            print("A executar IMC...")

            resultado = executar_itp_mc(N, regenera)
            resultados_R5.append(resultado)

            print(
                f"IMC: {resultado['Resultado']} "
                f"| {resultado['Tempo (s)']} s"
            )

        except Exception as e:
            print("Erro no IMC:", e)

            resultados_R5.append({
                "Algoritmo": "IMC",
                "N": N,
                "Regeneração": regenera,
                "Resultado": "Erro",
                "Tempo (s)": None,
                "Iterações": None,
                "Dimensão": None,
                "Erro": str(e)
            })

    df_R5 = pd.DataFrame(resultados_R5)

    df_R5
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ###links chats AI
    - https://chatgpt.com/share/6b18512b-cee0-83eb-8011-87d3e5be0021
    - https://chatgpt.com/share/6b18555e-6fa0-83eb-9f29-3320f0e060fc
    - https://chatgpt.com/share/6b1888d5-3d24-83ea-8c1e-203e98f3fa37
    - https://chatgpt.com/share/6b1888de-415c-83eb-a892-6eb5e5cec5df
    - https://chatgpt.com/share/6b1888de-415c-83eb-a892-6eb5e5cec5df
    - https://chatgpt.com/share/6b188910-b56c-83eb-8259-603549f95d30
    - https://chatgpt.com/share/6b18891a-4898-83ed-a176-41cc80df405a
    - https://chatgpt.com/share/6b188923-592c-83ed-8e08-c76f4e516f2d
    """)
    return


if __name__ == "__main__":
    app.run()

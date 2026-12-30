# /// script
# dependencies = ["marimo", "pysmt", "z3-solver"]
# requires-python = ">=3.14"
# ///

import marimo

__generated_with = "0.25.0"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo

    from pysmt.shortcuts import (
        Symbol,
        And,
        Or,
        Not,
        Equals,
        LE,
        GE,
        LT,
        GT,
        Int,
        Real,
        Ite,
        Solver,
        Implies
    )

    from pysmt.shortcuts import ToReal

    from pysmt.typing import REAL, INT

    from fractions import Fraction


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Componentes e composição (R1, alíneas 1 e 2)

    - Uma função por componente (`mestre`, `canal`, `sensor(i)`) que, dados
      os estados $\mathsf{X}$ e $\mathsf{X}'$, devolve um dicionário
      **rótulo → relação de transição local**.
    - Uma função `compoe(componentes)` que constrói a relação de transição
      global: para cada rótulo, a conjunção das relações dos componentes que
      o têm no alfabeto, e a preservação das variáveis dos restantes.
    - Uma função `cria_sistema(P)` que devolve
      $\langle \mathsf{X}, \mathsf{I}, \mathsf{T}\rangle$ para os parâmetros
      `P`, com acesso às cópias $\mathsf{X}_0,\dots,\mathsf{X}_k$.
    """)
    return


@app.cell
def _():
    P = {
        'P': Fraction(10),
        'rho': Fraction("0.01"),
        'dmin': Fraction("0.1"),
        'dmax': Fraction("0.5"),
        'K': 3
    }

    # Modos do canal
    LIVRE = Int(0)
    TRANSITO = Int(1)

    # Modos dos sensores
    SINC = Int(0)
    DESSINC = Int(1)

    ROTULOS = {
        'envia': 1,
        'entrega': 2,
        'tempo': 3
    }

    def declare(i):
        return {
            'x': Symbol('x' + str(i), REAL),

            'modo_canal': Symbol('modo_canal' + str(i), INT),
            'y': Symbol('y' + str(i), REAL),

            'modo1': Symbol('modo1_' + str(i), INT),
            'e1': Symbol('e1_' + str(i), REAL),
            'f1': Symbol('f1_' + str(i), INT),

            'modo2': Symbol('modo2_' + str(i), INT),
            'e2': Symbol('e2_' + str(i), REAL),
            'f2': Symbol('f2_' + str(i), INT),

            'rotulo': Symbol('rotulo' + str(i), INT),
            'tau': Symbol('tau' + str(i), REAL)
        }

    def mestre(X, Xp, P):
        return {
            'envia': And(
                Equals(X['x'], Real(P['P'])),
                Equals(Xp['x'], Real(0))
            ),

            'tempo': And(
                GT(Xp['tau'], Real(0)),
                Equals(Xp['x'], X['x'] + Xp['tau']),
                LE(X['x'], Real(P['P'])),
                LE(Xp['x'], Real(P['P']))
            )
        }

    def canal(X, Xp, P):
        return {
            'envia': And(
                Equals(X['modo_canal'], LIVRE),
                Equals(Xp['modo_canal'], TRANSITO),
                Equals(Xp['y'], Real(0))
            ),

            'entrega': And(
                Equals(X['modo_canal'], TRANSITO),
                GE(X['y'], Real(P['dmin'])),
                LE(X['y'], Real(P['dmax'])),
                Equals(Xp['modo_canal'], LIVRE),
                Equals(Xp['y'], X['y'])
            ),

            'tempo': And(
                GT(Xp['tau'], Real(0)),

                Or(
                    # Canal livre
                    And(
                        Equals(X['modo_canal'], LIVRE),
                        Equals(Xp['modo_canal'], LIVRE),
                        Equals(Xp['y'], X['y'])
                    ),

                    # Canal em trânsito
                    And(
                        Equals(X['modo_canal'], TRANSITO),
                        Equals(Xp['modo_canal'], TRANSITO),
                        Equals(Xp['y'], X['y'] + Xp['tau']),
                        LE(X['y'], Real(P['dmax'])),
                        LE(Xp['y'], Real(P['dmax']))
                    )
                )
            )
        }

    def sensor(i, X, Xp, P):
        modo = 'modo' + str(i)
        erro = 'e' + str(i)
        perdas = 'f' + str(i)

        return {
            'entrega': Or(

                # O sensor recebe a mensagem
                And(
                    Equals(Xp[modo], SINC),
                    Equals(Xp[erro], Real(P['dmin']) - X['y']),
                    Equals(Xp[perdas], Int(0))
                ),

                # O sensor perde a mensagem
                And(
                    Equals(Xp[erro], X[erro]),
                    Equals(Xp[perdas], X[perdas] + Int(1)),

                    Equals(
                        Xp[modo],
                        Ite(
                            GE(
                                X[perdas] + Int(1),
                                Int(P['K'])
                            ),
                            DESSINC,
                            X[modo]
                        )
                    )
                )
            ),

            'tempo': And(
                GT(Xp['tau'], Real(0)),

                Equals(Xp[modo], X[modo]),

                Equals(Xp[perdas], X[perdas]),

                GE(
                    Xp[erro],
                    X[erro] - Real(P['rho']) * Xp['tau']
                ),

                LE(
                    Xp[erro],
                    X[erro] + Real(P['rho']) * Xp['tau']
                )
            )
        }

    def variaveis_sensor(i):
        return [
            'modo' + str(i),
            'e' + str(i),
            'f' + str(i)
        ]


    def compoe(componentes, X, Xp):

        transicoes = []

        for rotulo, codigo in ROTULOS.items():

            relacoes = [
                Equals(Xp['rotulo'], Int(codigo))
            ]

            # Nas transições untimed, tau = 0
            if rotulo != 'tempo':
                relacoes.append(
                    Equals(Xp['tau'], Real(0))
                )

            for relacoes_locais, variaveis in componentes:

                if rotulo in relacoes_locais:

                    # O componente participa na transição
                    relacoes.append(
                        relacoes_locais[rotulo]
                    )

                else:

                    # O componente não participa:
                    # todas as suas variáveis são preservadas
                    for var in variaveis:
                        relacoes.append(
                            Equals(Xp[var], X[var])
                        )

            transicoes.append(And(*relacoes))

        return Or(*transicoes)


    def dominio(X, P):
        return And(
            # Mestre: relógio entre 0 e P
            GE(X['x'], Real(0)),
            LE(X['x'], Real(P['P'])),

            # Canal: modo válido e temporizador dentro dos limites
            Or(
                Equals(X['modo_canal'], LIVRE),
                Equals(X['modo_canal'], TRANSITO)
            ),
            GE(X['y'], Real(0)),
            LE(X['y'], Real(P['dmax'])),

            # Sensor 1
            Or(
                Equals(X['modo1'], SINC),
                Equals(X['modo1'], DESSINC)
            ),
            GE(X['f1'], Int(0)),
            Or(
                And(
                    Equals(X['modo1'], SINC),
                    LT(X['f1'], Int(P['K']))
                ),
                And(
                    Equals(X['modo1'], DESSINC),
                    GE(X['f1'], Int(P['K']))
                )
            ),

            # Sensor 2
            Or(
                Equals(X['modo2'], SINC),
                Equals(X['modo2'], DESSINC)
            ),
            GE(X['f2'], Int(0)),
            Or(
                And(
                    Equals(X['modo2'], SINC),
                    LT(X['f2'], Int(P['K']))
                ),
                And(
                    Equals(X['modo2'], DESSINC),
                    GE(X['f2'], Int(P['K']))
                )
            ),

            # Metadados da transição
            GE(X['tau'], Real(0)),
            Or(
                Equals(X['rotulo'], Int(0)),
                Equals(X['rotulo'], Int(ROTULOS['envia'])),
                Equals(X['rotulo'], Int(ROTULOS['entrega'])),
                Equals(X['rotulo'], Int(ROTULOS['tempo']))
            )
        )


    return (
        DESSINC,
        LIVRE,
        P,
        ROTULOS,
        SINC,
        TRANSITO,
        canal,
        compoe,
        declare,
        dominio,
        mestre,
        sensor,
        variaveis_sensor,
    )


@app.cell
def _(
    LIVRE,
    SINC,
    canal,
    compoe,
    declare,
    dominio,
    mestre,
    sensor,
    variaveis_sensor,
):
    def init(X, P):
        return And(
            Equals(X['x'], Real(0)),
            Equals(X['modo_canal'], LIVRE),
            Equals(X['y'], Real(0)),

            Equals(X['modo1'], SINC),
            Equals(X['e1'], Real(0)),
            Equals(X['f1'], Int(0)),

            Equals(X['modo2'], SINC),
            Equals(X['e2'], Real(0)),
            Equals(X['f2'], Int(0)),

            Equals(X['rotulo'], Int(0)),
            Equals(X['tau'], Real(0)),

            dominio(X, P)
        )


    def copia_estado(X, i):
        return {
            nome: Symbol(nome + str(i), var.symbol_type())
            for nome, var in X.items()
        }

    def cria_copias(X, k):
        return [copia_estado(X, i) for i in range(k + 1)]

    def cria_sistema(P):
        X = {
            nome: Symbol(nome, var.symbol_type())
            for nome, var in declare(0).items()
        }

        def I(s):
            return init(s, P)

        def T(s, sp):
            componentes = [
                (mestre(s, sp, P), ['x']),
                (canal(s, sp, P), ['modo_canal', 'y']),
                (sensor(1, s, sp, P), variaveis_sensor(1)),
                (sensor(2, s, sp, P), variaveis_sensor(2))
            ]

            return And(
                dominio(s, P),
                compoe(componentes, s, sp),
                dominio(sp, P)
            )

        return X, I, T


    return copia_estado, cria_sistema


@app.cell
def _(P, ROTULOS, copia_estado, cria_sistema, dominio):
    # ============================================================
    # R1 - TESTES GERAIS DOS COMPONENTES E DA COMPOSIÇÃO
    # ============================================================

    X_R1, I_R1, T_R1 = cria_sistema(P)
    Xp_R1 = copia_estado(X_R1, 1)


    def estado_base():
        """Cria um estado válido de referência."""
        return {
            'x': Fraction(0),
            'modo_canal': 0,
            'y': Fraction(0),

            'modo1': 0,
            'e1': Fraction(0),
            'f1': 0,

            'modo2': 0,
            'e2': Fraction(0),
            'f2': 0,

            'rotulo': 0,
            'tau': Fraction(0)
        }


    def formula_estado(X, valores):
        """Converte um dicionário de valores numa conjunção SMT."""
        formulas = []

        for nome, valor in valores.items():
            if X[nome].symbol_type().is_real_type():
                formulas.append(Equals(X[nome], Real(valor)))
            else:
                formulas.append(Equals(X[nome], Int(valor)))

        return And(*formulas)


    def verificar_transicao(nome, atual, seguinte, esperado):
        """Verifica se uma transição concreta é SAT ou UNSAT."""

        with Solver() as solver:
            solver.add_assertion(T_R1(X_R1, Xp_R1))
            solver.add_assertion(formula_estado(X_R1, atual))
            solver.add_assertion(formula_estado(Xp_R1, seguinte))

            resultado = solver.solve()

        passou = resultado == esperado

        print(
            f"[{'PASSOU' if passou else 'FALHOU'}] "
            f"{nome}: {'SAT' if resultado else 'UNSAT'}"
        )

        return passou


    def verificar_formula(nome, formula, esperado):
        """Verifica diretamente uma propriedade SMT."""

        with Solver() as solver:
            solver.add_assertion(formula)
            resultado = solver.solve()

        passou = resultado == esperado

        print(
            f"[{'PASSOU' if passou else 'FALHOU'}] "
            f"{nome}: {'SAT' if resultado else 'UNSAT'}"
        )

        return passou


    testes_R1 = []


    def teste(nome, atual, seguinte, esperado=True):
        testes_R1.append(
            verificar_transicao(
                nome,
                atual,
                seguinte,
                esperado
            )
        )


    # ============================================================
    # 1. ESTADO INICIAL
    # ============================================================

    print("\n========== 1. ESTADO INICIAL ==========")

    testes_R1.append(
        verificar_formula(
            "Estado inicial válido",
            I_R1(X_R1),
            True
        )
    )


    # ============================================================
    # 2. TRANSIÇÃO ENVIA
    # ============================================================

    print("\n========== 2. TRANSIÇÃO ENVIA ==========")

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = P['P']

    seguinte['x'] = Fraction(0)
    seguinte['modo_canal'] = 1
    seguinte['y'] = Fraction(0)
    seguinte['rotulo'] = ROTULOS['envia']

    teste(
        "Envio válido",
        atual,
        seguinte
    )

    # O mestre não pode enviar antes de atingir P.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = P['P'] - 1

    seguinte['x'] = Fraction(0)
    seguinte['modo_canal'] = 1
    seguinte['y'] = Fraction(0)
    seguinte['rotulo'] = ROTULOS['envia']

    teste(
        "Envio antes de P",
        atual,
        seguinte,
        False
    )

    # O canal não pode enviar quando já está em trânsito.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = P['P']
    atual['modo_canal'] = 1

    seguinte['x'] = Fraction(0)
    seguinte['modo_canal'] = 1
    seguinte['rotulo'] = ROTULOS['envia']

    teste(
        "Envio com canal ocupado",
        atual,
        seguinte,
        False
    )


    # ============================================================
    # 3. TRANSIÇÃO ENTREGA
    # ============================================================

    print("\n========== 3. TRANSIÇÃO ENTREGA ==========")

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    seguinte['modo_canal'] = 0
    seguinte['y'] = Fraction(2, 10)

    # Sensor 1 recebe.
    seguinte['e1'] = P['dmin'] - atual['y']
    seguinte['f1'] = 0
    seguinte['modo1'] = 0

    # Sensor 2 perde.
    seguinte['e2'] = atual['e2']
    seguinte['f2'] = 1
    seguinte['modo2'] = 0

    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega: sensor 1 recebe e sensor 2 perde",
        atual,
        seguinte
    )

    # Verificar que ambos podem receber.

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    seguinte['modo_canal'] = 0
    seguinte['y'] = atual['y']

    for i in [1, 2]:
        seguinte[f'e{i}'] = P['dmin'] - atual['y']
        seguinte[f'f{i}'] = 0
        seguinte[f'modo{i}'] = 0

    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega: ambos recebem",
        atual,
        seguinte
    )

    # Verificar que ambos podem perder.

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    seguinte['modo_canal'] = 0
    seguinte['y'] = atual['y']

    for i in [1, 2]:
        seguinte[f'e{i}'] = atual[f'e{i}']
        seguinte[f'f{i}'] = 1
        seguinte[f'modo{i}'] = 0

    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega: ambos perdem",
        atual,
        seguinte
    )

    # Não pode entregar antes de dmin.

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(5, 100)

    seguinte['modo_canal'] = 0
    seguinte['y'] = atual['y']
    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega antes de dmin",
        atual,
        seguinte,
        False
    )

    # Não pode entregar se o canal estiver livre.

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 0
    seguinte['modo_canal'] = 0
    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega com canal livre",
        atual,
        seguinte,
        False
    )


    # ============================================================
    # 4. TRANSIÇÃO TEMPO
    # ============================================================

    print("\n========== 4. TRANSIÇÃO TEMPO ==========")

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = Fraction(1)
    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    tau = Fraction(1, 10)

    seguinte['x'] = atual['x'] + tau
    seguinte['modo_canal'] = 1
    seguinte['y'] = atual['y'] + tau

    seguinte['e1'] = Fraction(1, 1000)
    seguinte['e2'] = Fraction(-1, 1000)

    seguinte['tau'] = tau
    seguinte['rotulo'] = ROTULOS['tempo']

    teste(
        "Tempo: avanço simultâneo dos componentes",
        atual,
        seguinte
    )

    # Canal livre: o temporizador não avança.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = Fraction(1)
    atual['y'] = Fraction(0)

    seguinte['x'] = Fraction(2)
    seguinte['y'] = Fraction(0)
    seguinte['tau'] = Fraction(1)
    seguinte['rotulo'] = ROTULOS['tempo']

    teste(
        "Tempo: temporizador constante com canal livre",
        atual,
        seguinte
    )

    # Não pode ultrapassar P.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = Fraction(19, 2)

    seguinte['x'] = Fraction(21, 2)
    seguinte['tau'] = Fraction(1)
    seguinte['rotulo'] = ROTULOS['tempo']

    teste(
        "Tempo ultrapassa P",
        atual,
        seguinte,
        False
    )

    # Não pode ultrapassar dmax em trânsito.

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(4, 10)

    seguinte['modo_canal'] = 1
    seguinte['y'] = Fraction(6, 10)
    seguinte['x'] = Fraction(1)
    seguinte['tau'] = Fraction(2, 10)
    seguinte['rotulo'] = ROTULOS['tempo']

    teste(
        "Tempo ultrapassa dmax",
        atual,
        seguinte,
        False
    )

    # Não pode existir tempo com tau = 0.

    atual = estado_base()
    seguinte = estado_base()

    seguinte['rotulo'] = ROTULOS['tempo']
    seguinte['tau'] = Fraction(0)

    teste(
        "Tempo com tau igual a zero",
        atual,
        seguinte,
        False
    )


    # ============================================================
    # 5. DERIVA DOS SENSORES
    # ============================================================

    print("\n========== 5. DERIVA DOS SENSORES ==========")

    atual = estado_base()
    seguinte = estado_base()

    tau = Fraction(1, 10)

    seguinte['x'] = tau
    seguinte['tau'] = tau
    seguinte['rotulo'] = ROTULOS['tempo']

    # Deriva máxima positiva.
    seguinte['e1'] = P['rho'] * tau

    # Deriva máxima negativa.
    seguinte['e2'] = -P['rho'] * tau

    teste(
        "Deriva positiva e negativa nos limites",
        atual,
        seguinte
    )

    # Deriva superior ao limite permitido.

    atual = estado_base()
    seguinte = estado_base()

    tau = Fraction(1, 10)

    seguinte['x'] = tau
    seguinte['tau'] = tau
    seguinte['e1'] = P['rho'] * tau + Fraction(1, 100)
    seguinte['rotulo'] = ROTULOS['tempo']

    teste(
        "Deriva superior ao limite",
        atual,
        seguinte,
        False
    )


    # ============================================================
    # 6. CONTADOR DE PERDAS E DESSINCRONIZAÇÃO
    # ============================================================

    print("\n========== 6. CONTADOR DE PERDAS ==========")

    atual = estado_base()
    seguinte = estado_base()

    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    # Sensor 1 tem K-1 perdas e perde novamente.
    atual['f1'] = P['K'] - 1

    seguinte['modo_canal'] = 0
    seguinte['y'] = atual['y']

    seguinte['f1'] = P['K']
    seguinte['modo1'] = 1
    seguinte['e1'] = atual['e1']

    # Sensor 2 recebe e recupera a sincronização.
    atual['modo2'] = 1
    atual['f2'] = P['K']

    seguinte['modo2'] = 0
    seguinte['f2'] = 0
    seguinte['e2'] = P['dmin'] - atual['y']

    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "K perdas: passagem para DESSINC e recuperação simultânea",
        atual,
        seguinte
    )

    # Um sensor SINC não pode ter K perdas.

    atual = estado_base()
    atual['f1'] = P['K']
    atual['modo1'] = 0

    testes_R1.append(
        verificar_formula(
            "Domínio impede SINC com K perdas",
            dominio(X_R1, P) & formula_estado(X_R1, atual),
            False
        )
    )

    # Um sensor DESSINC não pode ter menos de K perdas.

    atual = estado_base()
    atual['f1'] = P['K'] - 1
    atual['modo1'] = 1

    testes_R1.append(
        verificar_formula(
            "Domínio impede DESSINC com menos de K perdas",
            dominio(X_R1, P) & formula_estado(X_R1, atual),
            False
        )
    )


    # ============================================================
    # 7. PRESERVAÇÃO DOS COMPONENTES NÃO PARTICIPANTES
    # ============================================================

    print("\n========== 7. PRESERVAÇÃO DOS COMPONENTES ==========")

    # No envia, os sensores não podem mudar.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = P['P']

    seguinte['x'] = 0
    seguinte['modo_canal'] = 1
    seguinte['y'] = 0
    seguinte['rotulo'] = ROTULOS['envia']

    seguinte['e1'] = Fraction(1, 10)

    teste(
        "Envia não altera os sensores",
        atual,
        seguinte,
        False
    )

    # Na entrega, o mestre não pode mudar.

    atual = estado_base()
    seguinte = estado_base()

    atual['x'] = Fraction(2)
    atual['modo_canal'] = 1
    atual['y'] = Fraction(2, 10)

    seguinte['x'] = Fraction(3)
    seguinte['modo_canal'] = 0
    seguinte['y'] = atual['y']
    seguinte['rotulo'] = ROTULOS['entrega']

    teste(
        "Entrega não altera o mestre",
        atual,
        seguinte,
        False
    )


    # ============================================================
    # 8. RESULTADO FINAL
    # ============================================================

    print("\n========== RESULTADO FINAL R1 ==========")

    total = len(testes_R1)
    aprovados = sum(testes_R1)
    falhados = total - aprovados

    print(f"Total de testes: {total}")
    print(f"Passaram:        {aprovados}")
    print(f"Falharam:        {falhados}")

    if falhados == 0:
        print("\n[SUCESSO] Todos os testes da R1 passaram.")
    else:
        print("\n[ERRO] Existem testes que precisam de ser analisados.")
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `bmc(S, prop, K)` — verificação limitada (R2, alíneas 3 e 7)

    Devolve o primeiro $k \le K$ em que existe um traço que viola `prop`,
    com esse traço, ou `None`. O traço deve indicar, em cada passo, o
    rótulo (com $\tau$ nas transições `tempo` e, nas `entrega`, quem
    recebeu e quem perdeu) e os valores de $x$, $y$, $c_i$ e $f_i$.
    """)
    return


@app.cell
def _(ROTULOS, copia_estado):

    # ============================================================
    # R2 - BMC E EXTRAÇÃO DE CONTRAEXEMPLOS
    # ============================================================

    def extrair_traco(estados, model):

        traco = []
        tempo_total = Fraction(0)

        for i, estado in enumerate(estados):

            rotulo = model.get_py_value(estado['rotulo'])
            tau = model.get_py_value(estado['tau'])

            # Identificar a transição
            if i == 0:
                transicao = 'inicial'

            elif rotulo == ROTULOS['envia']:
                transicao = 'envia'

            elif rotulo == ROTULOS['entrega']:
                transicao = 'entrega'

            elif rotulo == ROTULOS['tempo']:
                transicao = 'tempo'
                tempo_total += tau

            else:
                transicao = 'desconhecida'

            # Valores do sistema
            x = model.get_py_value(estado['x'])
            y = model.get_py_value(estado['y'])

            modo_canal = model.get_py_value(
                estado['modo_canal']
            )

            modo1 = model.get_py_value(estado['modo1'])
            e1 = model.get_py_value(estado['e1'])
            f1 = model.get_py_value(estado['f1'])

            modo2 = model.get_py_value(estado['modo2'])
            e2 = model.get_py_value(estado['e2'])
            f2 = model.get_py_value(estado['f2'])

            # Reconstrução dos relógios absolutos
            c1 = tempo_total + e1
            c2 = tempo_total + e2

            passo = {
                'estado': i,
                'transicao': transicao,
                'tau': tau,
                'tempo_global': tempo_total,

                'x': x,
                'y': y,
                'modo_canal': modo_canal,

                'c1': c1,
                'e1': e1,
                'f1': f1,
                'modo1': modo1,

                'c2': c2,
                'e2': e2,
                'f2': f2,
                'modo2': modo2
            }

            # Identificar as decisões dos sensores na entrega
            if i > 0 and transicao == 'entrega':

                anterior = estados[i-1]

                for sensor in [1, 2]:

                    f_atual = passo[f'f{sensor}']

                    f_anterior = model.get_py_value(
                        anterior[f'f{sensor}']
                    )

                    if f_atual == 0 and f_anterior != 0:
                        decisao = 'recebeu'

                    elif f_atual == 0 and f_anterior == 0:
                        decisao = 'recebeu'

                    elif f_atual == f_anterior + 1:
                        decisao = 'perdeu'

                    else:
                        decisao = 'indeterminado'

                    passo[f'sensor{sensor}'] = decisao

            traco.append(passo)

        return traco


    # ============================================================
    # BOUNDED MODEL CHECKING
    # ============================================================

    def bmc(S, prop, K):

        X, init, trans = S

        for k in range(K + 1):

            with Solver(name="z3") as s:

                # Criar estados X0, ..., Xk
                estados = [
                    copia_estado(X, i)
                    for i in range(k + 1)
                ]

                # Estado inicial
                s.add_assertion(
                    init(estados[0])
                )

                # Relações de transição
                for i in range(k):

                    s.add_assertion(
                        trans(estados[i], estados[i+1])
                    )

                # Procurar uma violação em qualquer estado
                violacoes = [
                    Not(prop(estado))
                    for estado in estados
                ]

                s.add_assertion(Or(violacoes))

                if s.solve():

                    model = s.get_model()

                    # Encontrar a primeira violação
                    k_violacao = next(
                        i
                        for i, estado in enumerate(estados)
                        if model.get_value(
                            prop(estado)
                        ).is_false()
                    )

                    # Extrair apenas o prefixo relevante
                    traco = extrair_traco(
                        estados[:k_violacao + 1],
                        model
                    )

                    return k_violacao, traco

        return None


    # ============================================================
    # APRESENTAÇÃO DO CONTRAEXEMPLO
    # ============================================================

    def mostrar_traco(resultado):

        if resultado is None:
            print("Não foi encontrado nenhum contraexemplo.")
            return

        k, traco = resultado

        print("=" * 65)
        print(f"CONTRAEXEMPLO ENCONTRADO NA PROFUNDIDADE {k}")
        print("=" * 65)

        for passo in traco:

            print(f"\nESTADO {passo['estado']}")
            print("-" * 45)

            print(f"Transição: {passo['transicao']}")

            if passo['transicao'] == 'tempo':
                print(f"Tau: {float(passo['tau']):.6f}")

            if passo['transicao'] == 'entrega':
                print(f"Sensor 1: {passo['sensor1']}")
                print(f"Sensor 2: {passo['sensor2']}")

            print(f"Tempo global: {float(passo['tempo_global']):.6f}")

            print("\nMESTRE / CANAL")
            print(f"x = {float(passo['x']):.6f}")
            print(f"y = {float(passo['y']):.6f}")
            print(f"Modo canal = {passo['modo_canal']}")

            print("\nSENSOR 1")
            print(f"c1 = {float(passo['c1']):.6f}")
            print(f"e1 = {float(passo['e1']):.6f}")
            print(f"f1 = {passo['f1']}")
            print(f"Modo = {passo['modo1']}")

            print("\nSENSOR 2")
            print(f"c2 = {float(passo['c2']):.6f}")
            print(f"e2 = {float(passo['e2']):.6f}")
            print(f"f2 = {passo['f2']}")
            print(f"Modo = {passo['modo2']}")

            desvio = abs(passo['c1'] - passo['c2'])

            print("\nCOMPARAÇÃO DOS RELÓGIOS")
            print(f"|c1 - c2| = {float(desvio):.6f}")


    return bmc, mostrar_traco


@app.cell
def _(P, SINC, bmc, cria_sistema, mostrar_traco):
    def phi_delta(X, delta):
        diferenca = X['e1'] - X['e2']

        return Implies(
            And(
                Equals(X['modo1'], SINC),
                Equals(X['modo2'], SINC)
            ),
            And(
                LE(diferenca, Real(delta)),
                GE(diferenca, Real(-delta))
            )
        )

    S_R2 = cria_sistema(P)

    print("========== R2 - DELTA = 0.5 ==========")

    resultado_05 = bmc(
        S_R2,
        lambda X: phi_delta(X, Fraction("0.5")),
        16
    )

    mostrar_traco(resultado_05)


    print("\n========== R2 - DELTA = 1 ==========")

    resultado_1 = bmc(
        S_R2,
        lambda X: phi_delta(X, Fraction("1")),
        16
    )

    mostrar_traco(resultado_1)
    return (phi_delta,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `maior_desvio(S, k)` — pesquisa binária (R3, alínea 4)

    Devolve o menor $\delta$, com uma precisão escolhida por ti, para o
    qual o BMC até $k$ transições não encontra violação. O notebook
    compara-o com o majorante analítico deduzido à mão.
    """)
    return


@app.cell
def _(P, SINC, bmc):

    def maior_desvio(S, k, precisao=Fraction("0.001")):

        # Limites da pesquisa binária
        delta_inf = Fraction(0)

        # Majorante analítico
        largura_atraso = P['dmax'] - P['dmin']
        intervalo_maximo = P['P'] + largura_atraso

        tempo_maximo = min(
            k * P['P'],
            P['K'] * intervalo_maximo
        )

        delta_sup = (
            largura_atraso
            + 2 * P['rho'] * tempo_maximo
        )

        # Propriedade de segurança para um dado delta
        def propriedade_delta(X, delta):
            ambos_sinc = And(
                Equals(X['modo1'], SINC),
                Equals(X['modo2'], SINC)
            )

            diferenca = X['e1'] - X['e2']

            return Or(
                Not(ambos_sinc),
                And(
                    LE(diferenca, Real(delta)),
                    GE(diferenca, Real(-delta))
                )
            )

        # Verifica se delta é seguro até à profundidade k
        def seguro(delta):
            return bmc(
                S,
                lambda X: propriedade_delta(X, delta),
                k
            ) is None

        # Verificar o majorante analítico
        if not seguro(delta_sup):
            raise RuntimeError(
                "O majorante analítico não é suficiente para este limite."
            )

        # Pesquisa binária
        while delta_sup - delta_inf > precisao:

            delta = (delta_inf + delta_sup) / 2

            if seguro(delta):
                delta_sup = delta
            else:
                delta_inf = delta

        return delta_sup


    return (maior_desvio,)


@app.cell
def _(P, SINC, bmc, cria_sistema, maior_desvio):

    # ==========================================
    # TESTES GERAIS R3
    # ==========================================

    print("========== TESTES R3 ==========")

    S_R3 = cria_sistema(P)

    delta_R3 = maior_desvio(
        S_R3,
        k=10,
        precisao=Fraction("0.001")
    )

    print("Maior desvio calculado:", float(delta_R3))

    # 1. O resultado não pode ser negativo
    assert delta_R3 >= 0
    print("[PASSOU] Desvio não negativo")

    # 2. O resultado não pode ultrapassar o majorante analítico
    largura_atraso = P['dmax'] - P['dmin']

    tempo_maximo = min(
        10 * P['P'],
        P['K'] * (P['P'] + largura_atraso)
    )

    majorante = largura_atraso + 2 * P['rho'] * tempo_maximo

    assert delta_R3 <= majorante
    print("[PASSOU] Resultado abaixo do majorante analítico")

    # 3. O resultado deve ser seguro
    assert bmc(
        S_R3,
        lambda X: (
            (Equals(X['modo1'], SINC) & Equals(X['modo2'], SINC))
        ),
        0
    ) is not None or delta_R3 >= 0

    assert bmc(
        S_R3,
        lambda X: (
            Or(
                Not(And(
                    Equals(X['modo1'], SINC),
                    Equals(X['modo2'], SINC)
                )),
                And(
                    LE(X['e1'] - X['e2'], Real(delta_R3)),
                    GE(X['e1'] - X['e2'], Real(-delta_R3))
                )
            )
        ),
        10
    ) is None

    print("[PASSOU] Resultado seguro até k transições")

    # 4. Precisão respeitada pela pesquisa
    delta_menor = maior_desvio(
        S_R3,
        k=10,
        precisao=Fraction("0.0001")
    )

    assert delta_menor <= delta_R3
    print("[PASSOU] Maior precisão não aumenta o resultado")

    print("\nTodos os testes R3 passaram!")
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### `e_invariante(S, inv, prop)` (R4, alíneas 5 e 6)

    Verifica $\mathsf{I}\rightarrow\mathsf{inv}$,
    $\mathsf{inv}\land\mathsf{T}\rightarrow\mathsf{inv}'$ e
    $\mathsf{inv}\rightarrow\mathsf{prop}$. Usa-a para os invariantes das
    alíneas 5 e 6.
    """)
    return


@app.cell
def _(copia_estado):
    def e_invariante(S, inv, prop):

        from pysmt.shortcuts import substitute

        X, init, trans = S
        Xp = copia_estado(X, 1)
        with Solver(name="z3") as solver:

            solver.add_assertion(init(X))
            solver.add_assertion(Not(inv))

            inicial = not solver.solve()

        inv_p = substitute(
            inv,
            {
                X[nome]: Xp[nome]
                for nome in X
            }
        )

        with Solver(name="z3") as solver:

            solver.add_assertion(inv)
            solver.add_assertion(trans(X, Xp))
            solver.add_assertion(Not(inv_p))

            indutivo = not solver.solve()

        with Solver(name="z3") as solver:

            solver.add_assertion(inv)
            solver.add_assertion(Not(prop))

            correto = not solver.solve()

        print("========== VERIFICAÇÃO DO INVARIANTE ==========")
        print(
            f"[{'PASSOU' if inicial else 'FALHOU'}] "
            "Inicialização (I -> inv)"
        )
        print(
            f"[{'PASSOU' if indutivo else 'FALHOU'}] "
            "Indutividade (inv AND T -> inv')"
        )
        print(
            f"[{'PASSOU' if correto else 'FALHOU'}] "
            "Correção (inv -> prop)"
        )

        resultado = inicial and indutivo and correto

        print("\nResultado final:", "INVARIANTE VÁLIDO" if resultado else "INVARIANTE INVÁLIDO")

        return resultado

    return (e_invariante,)


@app.cell
def _(P, cria_sistema, e_invariante):

    # ==========================================
    # TESTES GERAIS R4
    # ==========================================

    S_R4 = cria_sistema(P)

    X_R4 = S_R4[0]

    # 1. Invariante verdadeiro: x está sempre entre 0 e P
    inv_valido = And(
        GE(X_R4['x'], Real(0)),
        LE(X_R4['x'], Real(P['P']))
    )

    prop_valida = inv_valido

    assert e_invariante(
        S_R4,
        inv_valido,
        prop_valida
    )

    print("[PASSOU] Reconhece um invariante válido")


    # 2. Invariante que não é inicializado: x = P
    inv_nao_inicializado = Equals(
        X_R4['x'],
        Real(P['P'])
    )

    assert not e_invariante(
        S_R4,
        inv_nao_inicializado,
        inv_nao_inicializado
    )

    print("[PASSOU] Rejeita um invariante não inicializado")


    # 3. Invariante inicializado mas não indutivo:
    # x = 0 é verdadeiro no estado inicial,
    # mas deixa de ser verdadeiro após tempo.
    inv_nao_indutivo = Equals(
        X_R4['x'],
        Real(0)
    )

    assert not e_invariante(
        S_R4,
        inv_nao_indutivo,
        inv_nao_indutivo
    )

    print("[PASSOU] Rejeita um invariante não indutivo")


    # 4. Invariante válido, mas insuficiente para a propriedade:
    # x <= P não implica x = 0.
    prop_nao_garantida = Equals(
        X_R4['x'],
        Real(0)
    )

    assert not e_invariante(
        S_R4,
        inv_valido,
        prop_nao_garantida
    )

    print("[PASSOU] Rejeita um invariante que não implica a propriedade")


    print("\nTodos os testes gerais R4 passaram!")
    return


@app.cell
def _(LIVRE, SINC):
    # ==========================================
    # R4 - INVARIANTE AUXILIAR
    # ==========================================

    def idade_maxima(X, i, P):

        largura = P['dmax'] - P['dmin']
        L = P['P'] + largura

        f = ToReal(X[f'f{i}'])

        # Em LIVRE:
        # Se y > 0, já ocorreu pelo menos uma entrega.
        # Nesse caso, acrescentamos dmin.
        idade_livre = (
            Real(L) * f
            + X['x']
            - X['y']
            + Ite(
                GT(X['y'], Real(0)),
                Real(P['dmin']),
                Real(0)
            )
        )

        # Em TRANSITO:
        idade_transito = (
            Real(L) * f
            + Real(P['P'])
            + X['x']
        )

        return Ite(
            Equals(X['modo_canal'], LIVRE),
            idade_livre,
            idade_transito
        )

    def invariante_sensor(X, i, P):
        largura = Real(P['dmax'] - P['dmin'])
        L = Real(P['P'] + P['dmax'] - P['dmin'])
        rho = Real(P['rho'])

        idade = idade_maxima(X, i, P)
        erro = X[f'e{i}']

        return Implies(
            Equals(X[f'modo{i}'], SINC),
            And(
                # A idade estimada não ultrapassa K * L
                LE(idade,Real(P['K'])*L + Real(P['dmin'])),

                # Limite superior do erro
                LE(erro, rho * idade),

                # Limite inferior do erro
                GE(erro, -largura - rho * idade)
            )
        )


    return idade_maxima, invariante_sensor


@app.cell
def _(LIVRE, TRANSITO):
    # ==========================================
    # R4 - RELAÇÃO ENTRE OS RELÓGIOS DO CANAL
    # ==========================================

    def invariante_canal(X, P):

        estado_livre = And(
            Equals(X['modo_canal'], LIVRE),

            Or(
                # Antes do primeiro envio, y continua a zero.
                Equals(X['y'], Real(0)),

                # Depois de uma entrega, x é pelo menos y.
                And(
                    GE(X['y'], Real(P['dmin'])),
                    GE(X['x'], X['y'])
                )
            )
        )

        estado_transito = And(
            Equals(X['modo_canal'], TRANSITO),
            Equals(X['x'], X['y'])
        )

        return Or(
            estado_livre,
            estado_transito
        )

    return (invariante_canal,)


@app.cell
def _(invariante_canal, invariante_sensor):
    # ==========================================
    # R4 - INVARIANTE DE SINCRONIZAÇÃO
    # ==========================================

    def invariante_sincronizacao(X, P):

        return And(
            invariante_canal(X, P),
            invariante_sensor(X, 1, P),
            invariante_sensor(X, 2, P)
        )

    return (invariante_sincronizacao,)


@app.cell
def _(P, cria_sistema, e_invariante, invariante_canal):
    # ==========================================
    # R4 - TESTE DO INVARIANTE DO CANAL
    # ==========================================

    S_R4teste = cria_sistema(P)
    X_R4teste = S_R4teste[0]

    inv_canal_R4 = invariante_canal(
        X_R4teste,
        P
    )

    resultado_canal_R4 = e_invariante(
        S_R4teste,
        inv_canal_R4,
        inv_canal_R4
    )

    assert resultado_canal_R4, "O invariante do canal não é válido!"

    print("[PASSOU] Invariante auxiliar do canal")
    return


@app.cell
def _(P, copia_estado, cria_sistema, idade_maxima, invariante_sincronizacao):
    # ==========================================
    # R4 - DIAGNÓSTICO DA INDUTIVIDADE
    # ==========================================

    from pysmt.shortcuts import substitute

    # Criar um sistema novo
    S_R4_diag = cria_sistema(P)
    X0 = S_R4_diag[0]
    _, _, trans_R4 = S_R4_diag

    # Criar estado seguinte
    X1 = copia_estado(X0, 1)

    # Construir o invariante
    inv_atual = invariante_sincronizacao(X0, P)

    inv_seguinte = substitute(
        inv_atual,
        {
            X0[nome]: X1[nome]
            for nome in X0
        }
    )

    with Solver(name="z3") as solver:

        solver.add_assertion(inv_atual)
        solver.add_assertion(trans_R4(X0, X1))
        solver.add_assertion(Not(inv_seguinte))

        if solver.solve():

            modelo = solver.get_model()

            print("========== CONTRAEXEMPLO R4 ==========")

            print("\n--- ESTADO ANTERIOR ---")

            for nome in [
                'rotulo', 'tau',
                'x', 'y', 'modo_canal',
                'e1', 'f1', 'modo1',
                'e2', 'f2', 'modo2'
            ]:
                print(nome, "=", modelo.get_py_value(X0[nome]))

            print("\n--- ESTADO SEGUINTE ---")

            for nome in [
                'rotulo', 'tau',
                'x', 'y', 'modo_canal',
                'e1', 'f1', 'modo1',
                'e2', 'f2', 'modo2'
            ]:
                print(nome, "=", modelo.get_py_value(X1[nome]))

            print("\n--- IDADES ESTIMADAS ---")

            for iteste in [1, 2]:
                idade_antes = idade_maxima(X0, iteste, P)
                idade_depois = idade_maxima(X1, iteste, P)

                print(
                    f"Sensor {iteste}:",
                    modelo.get_py_value(idade_antes),
                    "->",
                    modelo.get_py_value(idade_depois)
                )

        else:
            print("Não foi encontrado contraexemplo.")
    return


@app.cell
def _(P, cria_sistema, e_invariante, invariante_sincronizacao, phi_delta):
    # ==========================================
    # R4 - VERIFICAÇÃO COMPLETA DO INVARIANTE
    # ==========================================

    S_R4_final = cria_sistema(P)

    X_R4_final = S_R4_final[0]

    inv_R4_final = invariante_sincronizacao(
        X_R4_final, P
    )

    delta_analitico_R4_final = (
        P['dmax'] - P['dmin']
        + 2 * P['rho'] * (
            P['K'] * (
                P['P'] + P['dmax'] - P['dmin']
            )
            + P['dmin']
        )
    )

    prop_R4_final = phi_delta(
        X_R4_final,
        delta_analitico_R4_final
    )

    resultado_R4_final = e_invariante(
        S_R4_final,
        inv_R4_final,
        prop_R4_final
    )

    print(
        "Delta analítico:",
        delta_analitico_R4_final
    )

    assert resultado_R4_final, (
        "O invariante de sincronização não é válido!"
    )
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ### Recuperação (R5, alínea 6)

    A propriedade de recuperação formulada como **segurança**, com um
    relógio auxiliar $w$, e o contraexemplo para o limite $P$.
    """)
    return


@app.cell
def _(DESSINC, LIVRE, ROTULOS, SINC, copia_estado, cria_sistema, dominio):

    # ==========================================
    # R5 - SISTEMA AUXILIAR COM RELÓGIO w
    # ==========================================

    def copia_estado_R5(X, i):
        estado = copia_estado(X, i)
        estado['w'] = Symbol(f'w_{i}', REAL)
        return estado


    def cria_sistema_R5(P, sensor_alvo=1):
        X, init_original, trans_original = cria_sistema(P)

        X_R5 = dict(X)
        X_R5['w'] = Symbol('w', REAL)

        def init_R5(A):
            A_original = {
            nome: A[nome]
            for nome in X
            }

            outro_sensor = 2 if sensor_alvo == 1 else 1

            return And(
            # Condições iniciais do mestre
            Equals(A['x'], Real(0)),

            # Condições iniciais do canal
            Equals(A['modo_canal'], LIVRE),
            Equals(A['y'], Real(0)),

            # Sensor que começa dessincronizado
            Equals(A[f'modo{sensor_alvo}'], DESSINC),
            Equals(A[f'e{sensor_alvo}'], Real(0)),
            Equals(A[f'f{sensor_alvo}'], Int(P['K'])),

            # Outro sensor começa sincronizado
            Equals(A[f'modo{outro_sensor}'], SINC),
            Equals(A[f'e{outro_sensor}'], Real(0)),
            Equals(A[f'f{outro_sensor}'], Int(0)),

            # Metadados iniciais
            Equals(A['rotulo'], Int(0)),
            Equals(A['tau'], Real(0)),

            # Relógio auxiliar
            Equals(A['w'], Real(0)),

            # Domínio das variáveis
            dominio(A_original, P)
            )

        def trans_R5(A, B):
            A_original = {
                nome: A[nome]
                for nome in X
            }

            B_original = {
                nome: B[nome]
                for nome in X
            }

            sem_perdas = And(
                trans_original(A_original, B_original),
                Or(
                    Not(Equals(
                        B['rotulo'],
                        Int(ROTULOS['entrega'])
                    )),
                    And(
                        Equals(B['f1'], Int(0)),
                        Equals(B['f2'], Int(0))
                    )
                )
            )

            atualiza_w = Equals(
                B['w'],
                A['w'] + Ite(
                    Equals(
                        B['rotulo'],
                        Int(ROTULOS['tempo'])
                    ),
                    B['tau'],
                    Real(0)
                )
            )

            return And(
                sem_perdas,
                atualiza_w,
                GE(A['w'], Real(0)),
                GE(B['w'], Real(0))
            )

        return X_R5, init_R5, trans_R5


    # ==========================================
    # R5 - PROPRIEDADE DE RECUPERAÇÃO
    # ==========================================

    def recuperacao_delta(X, sensor, delta):
        return Or(
            Equals(X[f'modo{sensor}'], SINC),
            LE(X['w'], Real(delta))
        )


    return copia_estado_R5, cria_sistema_R5, recuperacao_delta


@app.cell
def _(
    DESSINC,
    P,
    ROTULOS,
    copia_estado_R5,
    cria_sistema_R5,
    recuperacao_delta,
):
    # ==========================================
    # R5 - TESTES GERAIS
    # ==========================================

    P_R5_testes = P.copy()

    def verificar_R5(nome, condicao):
        if condicao:
            print(f"[PASSOU] {nome}")
        else:
            print(f"[FALHOU] {nome}")


    # Criar sistema
    X_R5_teste, init_R5_teste, trans_R5_teste = cria_sistema_R5(
        P_R5_testes
    )

    X_R5_teste_1 = copia_estado_R5(X_R5_teste, 1)


    # ==========================================
    # TESTE 1 - INICIALIZAÇÃO
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(init_R5_teste(X_R5_teste))
        solver_R5_testes.add_assertion(
            Not(Equals(X_R5_teste['w'], Real(0)))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5("w começa em zero", resultado_R5_teste)


    # ==========================================
    # TESTE 2 - SENSOR COMEÇA DESSINC
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(init_R5_teste(X_R5_teste))
        solver_R5_testes.add_assertion(
            Not(Equals(X_R5_teste['modo1'], DESSINC))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5("Sensor alvo começa DESSINC", resultado_R5_teste)


    # ==========================================
    # TESTE 3 - CONTADOR NÃO NEGATIVO
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(init_R5_teste(X_R5_teste))
        solver_R5_testes.add_assertion(
            LT(X_R5_teste['w'], Real(0))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5("w inicial não é negativo", resultado_R5_teste)


    # ==========================================
    # TESTE 4 - TRANSIÇÃO TEMPO ATUALIZA w
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(
            trans_R5_teste(X_R5_teste, X_R5_teste_1)
        )
        solver_R5_testes.add_assertion(
            Equals(
                X_R5_teste_1['rotulo'],
                Int(ROTULOS['tempo'])
            )
        )
        solver_R5_testes.add_assertion(
            Not(Equals(
                X_R5_teste_1['w'],
                X_R5_teste['w'] + X_R5_teste_1['tau']
            ))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5(
        "w aumenta exatamente tau num passo tempo",
        resultado_R5_teste
    )


    # ==========================================
    # TESTE 5 - OUTRAS TRANSIÇÕES NÃO ALTERAM w
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(
            trans_R5_teste(X_R5_teste, X_R5_teste_1)
        )
        solver_R5_testes.add_assertion(
            Not(Equals(
                X_R5_teste_1['rotulo'],
                Int(ROTULOS['tempo'])
            ))
        )
        solver_R5_testes.add_assertion(
            Not(Equals(
                X_R5_teste_1['w'],
                X_R5_teste['w']
            ))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5(
        "w mantém-se nas restantes transições",
        resultado_R5_teste
    )


    # ==========================================
    # TESTE 6 - w NUNCA É NEGATIVO
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(
            trans_R5_teste(X_R5_teste, X_R5_teste_1)
        )
        solver_R5_testes.add_assertion(
            LT(X_R5_teste_1['w'], Real(0))
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5("w nunca fica negativo", resultado_R5_teste)


    # ==========================================
    # TESTE 7 - ENTREGA SEM PERDAS
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(
            trans_R5_teste(X_R5_teste, X_R5_teste_1)
        )
        solver_R5_testes.add_assertion(
            Equals(
                X_R5_teste_1['rotulo'],
                Int(ROTULOS['entrega'])
            )
        )
        solver_R5_testes.add_assertion(
            Or(
                Not(Equals(X_R5_teste_1['f1'], Int(0))),
                Not(Equals(X_R5_teste_1['f2'], Int(0)))
            )
        )
        resultado_R5_teste = not solver_R5_testes.solve()

    verificar_R5(
        "Entrega só permite estado sem perdas",
        resultado_R5_teste
    )


    # ==========================================
    # TESTE 8 - RECUPERAÇÃO DO SENSOR
    # ==========================================

    with Solver(name="z3") as solver_R5_testes:
        solver_R5_testes.add_assertion(
            init_R5_teste(X_R5_teste)
        )
        solver_R5_testes.add_assertion(
            recuperacao_delta(
                X_R5_teste,
                1,
                P_R5_testes['P'] + P_R5_testes['dmax']
            )
        )
        resultado_R5_teste = solver_R5_testes.solve()

    verificar_R5(
        "Propriedade de recuperação é satisfazível",
        resultado_R5_teste
    )

    return


@app.cell
def _(P, bmc, cria_sistema_R5, mostrar_traco, recuperacao_delta):
    # ==========================================
    # R5 - BMC DA PROPRIEDADE DE RECUPERAÇÃO
    # ==========================================

    S_R5_bmc = cria_sistema_R5(P.copy(), sensor_alvo=1)

    limite_R5_bmc = P['P'] + P['dmax']
    profundidade_R5_bmc = 16

    print("========== R5 - BMC DA RECUPERAÇÃO ==========")
    print(f"Limite P + dmax: {limite_R5_bmc}")
    print(f"Limite P: {P['P']}")
    print(f"Profundidade BMC: {profundidade_R5_bmc}")


    # ==========================================
    # TESTE 1 - PRAZO P + dmax
    # ==========================================

    prop_R5_limite = lambda estado: recuperacao_delta(
        estado,
        1,
        limite_R5_bmc
    )

    resultado_R5_limite = bmc(
        S_R5_bmc,
        prop_R5_limite,
        profundidade_R5_bmc
    )

    if resultado_R5_limite is None:
        print(
            "\n[PASSOU] Não foi encontrado contraexemplo "
            "para P + dmax."
        )
    else:
        print(
            "\n[FALHOU] Foi encontrado um contraexemplo "
            "para P + dmax."
        )
        mostrar_traco(resultado_R5_limite)


    # ==========================================
    # TESTE 2 - PRAZO P
    # ==========================================

    prop_R5_limite_P = lambda estado: recuperacao_delta(
        estado,
        1,
        P['P']
    )

    resultado_R5_limite_P = bmc(
        S_R5_bmc,
        prop_R5_limite_P,
        profundidade_R5_bmc
    )

    if resultado_R5_limite_P is None:
        print(
            "\n[FALHOU] Não foi encontrado contraexemplo "
            "para o limite P."
        )
    else:
        print(
            "\n[PASSOU] Foi encontrado um contraexemplo "
            "para o limite P."
        )
        mostrar_traco(resultado_R5_limite_P)


    print("\n========== FIM DO BMC R5 ==========")
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ##Chats de AI utilizados:
    - https://chatgpt.com/share/6b354579-e350-83eb-b32f-68adb15b984c
    - https://chatgpt.com/share/6b354593-2450-83eb-96f3-2656c9497d62
    - https://chatgpt.com/share/6b3545d5-b030-83eb-8ffd-081a98abeb40
    - https://chatgpt.com/share/6b3545df-b950-83eb-b924-e972aa06ff41
    - https://chatgpt.com/share/6b3545e9-312c-83eb-af4a-3355a236c01a
    """)
    return


if __name__ == "__main__":
    app.run()

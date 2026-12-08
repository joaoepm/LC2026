# Exercício 2: Raiz quadrada inteira

## Enunciado

Considere o seguinte programa:

```
1  INPUT  n
2  assume 0 <= n < B
3  r, s, t = 0, 1, 1
4  while s <= n:
5      r, t = r + 1, t + 2
6      s = s + t
7  OUTPUT r
8  assert r^2 <= n < (r+1)^2
```

As variáveis são inteiros sem sinal de `w` bits (com `w` par). Considera-se estado de erro o "overflow" na soma `s + t`.

## Pretende-se

**1.** Identificar o CFA que representa o programa: os locais, as guardas, o transformador de predicados "weakest pre-condition" de cada local e os locais `error` e `stop`.

**2.** Escrever os dois sistemas de CHCs, o orientado às pré-condições e o orientado às pós-condições. Tentar resolvê-los com o Spacer em `BitVec`, para `w` pequeno, e em `Int`; documentar os limites encontrados.

**3.** Determinar o maior `B`, em função de `w`, para o qual o local `error` é inacessível. Provar que o programa é seguro para esse `B` e inseguro para `B + 1`.

**4.** Provar que o programa termina sempre, usando uma função de "ranking" codificada em CHCs ou a metodologia dos "look-aheads".
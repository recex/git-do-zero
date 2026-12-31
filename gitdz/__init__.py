"""gitdz — um Git implementado do zero, em Python, sem dependência externa.

O objetivo não é substituir o Git. É mostrar que o formato de dados do Git é
simples o suficiente para ser reimplementado, e provar isso com o próprio Git:

    $ gitdz init
    $ gitdz add .
    $ gitdz commit -m "primeiro commit"
    $ git log --oneline          # o git de verdade lê o que o gitdz escreveu
"""

__version__ = "1.0.0"

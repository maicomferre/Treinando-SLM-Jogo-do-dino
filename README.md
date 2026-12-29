# Jogo do dino

Arquivo *dino.py* criado pelo deepseek é uma class que da pra importar em outros arquivos e tornar o game usável. Essa versão é bem simplificada, aqui não vou usar nenhum tipo de OCR ou conversão de imagem em caractereres. Serão todos eventos capturados do teclado.

![Demonstração](exemplos/dino_corre.webp)

O que quero fazer com isso? Entender:
SFT/RL, estruturas básicas de um LLM, como lm_head, layes(camadas), tokenizer
Reforçar um pouco do python, apesar da engine do game ter sido feita pelo DS.


Ordem que vou criar:

## Tokenizer

3 tokens apenas:
- 1 Representa o estado *NADA*
- 2 Representa as teclas *PULAR*, *ABAIXAR*
* O SLM só vai conseguir emitir um token por vez e essa é a ideia
ou não faz NADA ou ao ver um cacto ele *PULAR* ou um passaro ele *ABAIXAR*



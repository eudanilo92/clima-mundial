import random

# Base fixa de frases clássicas
FIXED_QUOTES = {
    "hot": [
        "Tá dando pra fritar um ovo nesse chão!",
        "O sol hoje resolveu fazer hora extra em cima da gente.",
    ],
    "snow": [
        "Já pode tirar a cerveja da calçada que está bem gelada!",
        "Modo freezer ativado: até o pensamento congelou.",
    ],
    "rain": [
        "Com essa água toda, já posso deixar o carro e comprar um bote!",
        "Nem guarda-chuva aguenta, hoje é caso de remo mesmo.",
    ],
}

# Matrizes combinatórias (20 × 20 × 25 = 10.000 combinações por categoria)
OPENERS = {
    "hot": [
        "Hoje tá tão quente que", "Com esse calor,", "O termômetro chorou porque",
        "A previsão é simples:", "Nesse forno ao ar livre,", "Nem a sombra aguenta:",
        "Se sair na rua,", "O asfalto tá dizendo:", "Sol nível chefe final:",
        "Aviso oficial do verão:", "O ventilador pediu demissão:", "Tá tão seco e quente que",
        "Clima de churrasqueira:", "Até o gelo suou:", "Alerta de derretimento:",
        "O sol mandou avisar:", "Em pleno modo sauna,", "Temperatura de deserto:",
        "Não é calor, é abraço térmico:", "Se piscar,",
    ],
    "rain": [
        "Chuva nível dilúvio:", "Com tanta água assim,", "O céu abriu a torneira:",
        "Previsão de hoje:", "Nem o pato quer sair:", "Rua virou rio:",
        "Trânsito em modo aquático:", "Hora do snorkel:", "Chuva sem dó:",
        "Parece que esqueceram o chuveiro ligado:", "Água por todo lado:", "Clima de submarino:",
        "Dia oficial do sofá:", "Se for sair,", "A nuvem resolveu desabafar:",
        "Enchente de emoções:", "Tempo de capa amarela:", "Maré urbana alta:",
        "Nem o limpador vence:", "Hoje a gente não anda,",
    ],
    "snow": [
        "Frio nível Ártico:", "Caiu neve suficiente pra", "Congelou até o Wi-Fi:",
        "Clima de geladeira:", "Pinguins aprovaram:", "O nariz já era:",
        "Dia de 5 cobertores:", "Modo inverno absoluto:", "A rua virou pista de patinação:",
        "Se respirar forte,", "Nem o urso polar sairia:", "Gelou geral:",
        "Temperatura negativa:", "Aviso de nevasca:", "Hoje o chuveiro vira prioridade:",
        "Tempo de chocolate quente:", "Congelador aberto:", "Branco até onde a vista alcança:",
        "Saindo fumaça da boca:", "Frio de bater queixo:",
    ],
    "beach": [
        "Na orla hoje:", "Clima de praia:", "Pé na areia avisando:",
        "O mar mandou dizer:", "Maré boa pra", "Entre uma onda e outra,",
        "Só falta a cadeira de praia:", "Brisa do mar chegando:", "Dia de maresia:",
        "Se a vida te der ondas,", "Sol, sal e previsão:", "Cuidado com o camarão:",
        "A ressaca hoje é só do mar:", "Areia, água de coco e", "No calçadão,",
        "Surfando na previsão:", "O guarda-sol tá pronto:", "Sem eira nem beira, só praia:",
        "Hoje a onda é", "Tempo de chinelo:",
    ],
    "mild": [
        "Clima perfeitinho:", "Nem tanto ao céu, nem tanto à terra:", "Temperatura de comercial:",
        "Dia equilibrado:", "O tempo resolveu colaborar:", "Nem frio, nem calor:",
        "Clima de respeito:", "Janela aberta e paz:", "Agradável até demais:",
        "Meteorologia de bom humor:", "Só alegria térmica:", "Conforto puro:",
        "Dia oficial de caminhada:", "Sem drama climático hoje:", "Temperatura VIP:",
        "Aquele frescor honesto:", "Previsão sem sustos:", "Tudo tranquilo no céu:",
        "Equilíbrio absoluto:", "Tempo nota 10:",
    ],
}

MIDDLES = {
    "hot": [
        "dá pra assar pão de queijo no capô", "a água do chuveiro já sai fervendo",
        "o sorvete desiste em 3 segundos", "até o cacto pediu água",
        "o cachorro tá dormindo em cima do azulejo", "a camiseta gruda só de olhar",
        "dá pra passar roupa com o vento", "o ar-condicionado virou membro da família",
        "a sombra tá valendo ouro", "até o chão tá pedindo protetor solar",
        "o termômetro pediu férias", "tá dando pra fritar um ovo na calçada",
        "a piscina virou sopa", "o vento parece secador de cabelo",
        "dá pra sentir o sol fazendo bullying", "ninguém merece encarar o meio-dia",
        "a garrafinha virou item de sobrevivência", "o sorvete vira suco no caixa",
        "o asfalto tá brilhando de calor", "até o mosquito tá de regata",
    ],
    "rain": [
        "já dá pra ir pro trabalho de caiaque", "o carro deveria vir com hélice",
        "o guarda-chuva vira paraquedas ao contrário", "a rua virou parque aquático",
        "tá chovendo até dentro dos pensamentos", "só falta aparecer um tubarão",
        "é melhor trocar o tênis por pé de pato", "o sapato já pediu divórcio",
        "até os peixes acham que exagerou", "a nuvem tá de mal com a seca",
        "é dia de bote inflável na garagem", "nem a goteira tá dando conta",
        "o trânsito tá nadando contra a corrente", "o café quente é obrigatório",
        "a janela virou cachoeira particular", "a poça virou lagoa municipal",
        "o vento joga água até na alma", "dá pra lavar a roupa só saindo na porta",
        "tá caindo água em alta definição", "o céu não tá pra brincadeira",
    ],
    "snow": [
        "a cerveja gela em 2 minutos na janela", "o banho exige coragem olímpica",
        "até o café esfria antes do primeiro gole", "a luva virou extensão da mão",
        "dá pra fazer um boneco de neve na vaga do carro", "o casaco pesa mais que você",
        "ninguém tem coragem de tirar a mão do bolso", "o lençol parece recém-saído do freezer",
        "até o cachorro pediu um moletom", "a orelha perde a sensibilidade na esquina",
        "o chão tá escorregadio demais pra confiar", "é dia de três meias e zero vergonha",
        "a neblina tá escondendo até o vizinho", "o ar dói no pulmão",
        "a geladeira tá esquentando comparado à rua", "a pá virou ferramenta diária",
        "ninguém larga o aquecedor", "o cachecol dá três voltas no pescoço",
        "é impossível digitar sem congelar os dedos", "o inverno veio com vontade",
    ],
    "beach": [
        "o protetor solar é mais importante que o celular", "não dá pra dar bobeira com o sol",
        "até o caranguejo tá esperando a previsão", "a areia já tá testando quem anda descalço",
        "o mar tá mais convidativo que segunda-feira", "não esquece o chinelo pra não virar churrasco de pé",
        "a brisa resolve qualquer estresse", "dá pra ouvir o oceano rindo do trânsito",
        "todo mundo vira surfista de sofá", "a água de coco tá chamando seu nome",
        "não deixe a onda passar batida", "a praia tá te devendo zero problemas",
        "até a gaivota tá com inveja do clima", "melhor garantir seu lugar na sombra",
        "o sal no cabelo já é acessório", "a maré virou seu relógio oficial",
        "quem não gosta de mar só não tá lá hoje", "o horizonte tá de cinema",
        "só não vai ficar vermelho feito pimentão", "a areia nunca esquece quem fugiu dela",
    ],
    "mild": [
        "dá pra usar jaqueta ou camiseta sem errar", "o ar tá leve do jeito certo",
        "ninguém reclama do clima hoje", "é o famoso tempo de paz mundial",
        "dá pra abrir todas as janelas sem medo", "o corpo agradece cada respirada",
        "zero desculpa pra não sair um pouco", "nem precisa pensar no ar-condicionado",
        "a brisa tá na medida exata", "é dia de aproveitar sem pressa",
        "tá bom pra café ou pra suco gelado", "o clima tá mais estável que boleto",
        "dá pra caminhar sem suar e sem tremer", "todo mundo sai de bom humor",
        "parece até final de tarde eterno", "tudo flui melhor com esse tempo",
        "a natureza caprichou no ajuste fino", "é raro mas acontece sempre que dá",
        "o termômetro tá sorrindo", "dia oficial de zero reclamação",
    ],
}

ENDINGS = [
    "vai com calma!", "boa sorte aí fora!", "hidrate-se (ou se agasalhe).",
    "avisa a família!", "depois não diga que não avisei.", "força, guerreiro(a).",
    "respira fundo e vai!", "hoje é teste de resistência.", "fica a dica!",
    "só os fortes sobrevivem.", "que os jogos comecem.", "tá anotado!",
    "cuida bem de você.", "a previsão não mente.", "não dá pra brincar.",
    "é sobre isso.", "paciência é tudo.", "vai na fé!",
    "respeita o clima!", "não subestime o céu.", "preparo é essencial.",
    "siga o protocolo.", "sem drama, só humor.", "tô só observando.",
    "aproveita o momento!",
]
# 20 x 20 x 25 = 10.000 combinações por categoria (50.000 no total)

def get_funny_quote(temp_c: float, rain_mm: float, snow_cm: float, is_coastal: bool) -> str:
    if snow_cm > 0.1:
        cat = "snow"
    elif rain_mm >= 5.0:
        cat = "rain"
    elif temp_c >= 31.0:
        cat = "hot"
    elif is_coastal:
        cat = "beach"
    else:
        cat = "mild"

    # 30% de chance de usar uma das frases fixas clássicas, se houver
    if cat in FIXED_QUOTES and random.random() < 0.30:
        return random.choice(FIXED_QUOTES[cat])

    return f"{random.choice(OPENERS[cat])} {random.choice(MIDDLES[cat])} — {random.choice(ENDINGS)}"
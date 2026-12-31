import json
from pathlib import Path
from dino import Dino
from llm.tokenizer_gen import vocabulario


class DataSet:
    partidas:list[list[int]] = []
    partida_atual:list[int] = []
    aguardando_reinicio = False

    IGNORAR_ULTIMOS_FRAMES = 30

    def __init__(self):
        pass

    def atualiza_partida_atual(self, estado_atual:dict[str, any]):
        obj_dist = 900
        obj_y = 0.0

        dino_y = estado_atual['dino']["y"]
        speed = estado_atual['speed']

        if len(estado_atual['obstacles']) > 0:
            obj_dist = estado_atual['obstacles'][0]['dx']
            obj_y = estado_atual['obstacles'][0]['y']

        tecla = vocabulario.index('NADA')

        if estado_atual['keys']['K_UP']:
            tecla = vocabulario.index('PULAR')
        elif estado_atual['keys']['K_DOWN']:
            tecla = vocabulario.index('ABAIXAR')

        estado_atual = [obj_dist, obj_y, dino_y, speed, tecla]
        self.partida_atual.append(estado_atual)

    def controle(self,dino: Dino):

        if dino.game_over:
            if not self.aguardando_reinicio:
                partida_atual_size = len(self.partida_atual)
                if partida_atual_size > self.IGNORAR_ULTIMOS_FRAMES:

                    self.partidas.append(self.partida_atual[:-self.IGNORAR_ULTIMOS_FRAMES])
                    print(f"Partida salva: | Score: {dino.score} | Eventos: {partida_atual_size - self.IGNORAR_ULTIMOS_FRAMES:,}")
                self.aguardando_reinicio = True
                self.partida_atual = []

            if dino.K_UP:
                self.aguardando_reinicio = False
                dino.reset()
            return

        self.atualiza_partida_atual(dino.get_state())

    def save(self):
        dataset_file = Path(__file__).parent / "dino_dataset.json"
        if dataset_file.exists():
            print(f"{dataset_file} substituirá o arquivo existente")

        with open(dataset_file, "w", encoding="utf-8") as f:
            json.dump({
                'VOCAB': vocabulario,
                'partidas': self.partidas,
            },f)
        print(f"Dataset salvo, {dataset_file}")

if __name__ == '__main__':
    print("///////// Iniciando Jogo - Modo geração do dataset")
    print("Tokens existentes: ", vocabulario)


    dataset = DataSet()
    dino = Dino()

    try:
        dino.play(controller=dataset.controle)

    finally:
        dataset.save()
        dino.close()

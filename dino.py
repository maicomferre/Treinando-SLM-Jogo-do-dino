"""Jogo do dino em arquivo único, importável e observável.

O módulo expõe a classe :class:`Dino`. Ela abre uma janela jogável pelo
teclado e também permite controlar, acompanhar e registrar a partida por
código::

    import dino

    jogo = dino.Dino()
    jogo.play()

Teclas de jogo suportadas
-------------------------
Somente duas, expostas como atributos booleanos da instância:

``K_UP``
    Pular (e reiniciar a partida na tela de fim de jogo do modo humano).
``K_DOWN``
    Abaixar no chão; no ar, faz o dino cair mais rápido.

As teclas também podem ser acionadas pelo código::

    jogo.K_UP = True
    jogo.step()
    jogo.K_UP = False

Qualquer outro nome ``K_*`` levanta :class:`AttributeError`. A tecla ``ESC``
e o botão de fechar a janela apenas encerram o loop visual; não são entradas
do jogo.

Eventos
-------
Cada evento é um :class:`GameEvent` com ``name``, ``frame``, ``time`` e
``data``. Os nomes emitidos são:

``jump``
    O dino saiu do chão.
``land``
    O dino tocou o chão.
``duck_start`` / ``duck_end``
    O dino começou ou terminou de abaixar no chão.
``obstacle_spawned``
    Um obstáculo entrou pela direita (``kind``, ``variant``, ``x``, ``y``).
``obstacle_passed``
    O dino passou por um obstáculo sem bater (``kind``, ``variant``).
``collision``
    O dino bateu em algo (``cause``, ``variant``, posição do obstáculo).
``game_over``
    A partida terminou (``cause``, ``variant``, ``score``, ``elapsed_time``).
``speed_increase``
    A velocidade subiu (``speed``, ``score``).

``cause``/``kind`` vale ``"cactus"`` ou ``"bird"``. O histórico é limpo a
cada :meth:`Dino.reset` e pode ser lido em ``jogo.events`` ou
``jogo.last_event``.

Coordenadas
-----------
A tela lógica tem 900 x 300 pixels, com origem no canto superior esquerdo e
``y`` crescendo para baixo. ``get_state()`` devolve caixas de colisão
(``x``, ``y``, ``width``, ``height``) e, para cada obstáculo, ``dx`` igual à
distância horizontal entre a borda esquerda da caixa do dino e a borda
esquerda da caixa do obstáculo (negativa quando o obstáculo já passou).
"""

from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402  (o aviso do pygame é silenciado antes do import)

__all__ = ["Dino", "GameEvent"]


# ---------------------------------------------------------------------------
# Configuração visual e de jogabilidade
# ---------------------------------------------------------------------------

WIDTH = 900
HEIGHT = 300
FPS = 60
GROUND_Y = 244
DINO_X = 64

START_SPEED = 330.0
MAX_SPEED = 660.0
SPEED_STEP = 22.0
SPEED_SCORE_STEP = 100
SCORE_DISTANCE = 10.0

GRAVITY = 2350.0
JUMP_SPEED = 760.0
FAST_FALL_FACTOR = 2.1

BIRD_UNLOCK_SCORE = 120
BIRD_CHANCE = 0.34

PIXEL = 2

SKY_COLOR = (249, 246, 238)
SUN_COLOR = (247, 215, 154)
SUN_HALO_COLOR = (251, 233, 198)
DUNE_FAR_COLOR = (241, 234, 219)
DUNE_NEAR_COLOR = (234, 225, 207)
CLOUD_COLOR = (232, 226, 213)
INK_COLOR = (67, 73, 70)
INK_SOFT_COLOR = (104, 109, 103)
SCARF_COLOR = (224, 100, 60)
CACTUS_DARK = (62, 108, 83)
CACTUS_LIGHT = (94, 143, 111)
BIRD_DARK = (71, 82, 84)
BIRD_LIGHT = (122, 137, 135)
BIRD_BEAK = (224, 100, 60)
GROUND_COLOR = (86, 80, 70)
GROUND_DETAIL = (181, 171, 153)
CARD_COLOR = (253, 251, 246)
SHADOW_COLOR = (216, 208, 193)

_GROUND_TILE = 300


# ---------------------------------------------------------------------------
# Arte em pixel (matrizes de caracteres viram superfícies na inicialização)
# ---------------------------------------------------------------------------

_DINO_RUN_A = (
    "............########....",
    "...........##########...",
    "...........###.######...",
    "...........##########...",
    "...........###########..",
    "...........###########..",
    "...........#########....",
    "...........######.......",
    ".......rrrr#######......",
    "........rrr########.....",
    ".....###############....",
    "...##################...",
    "..####################..",
    ".#####################..",
    "#######################.",
    "######################..",
    ".###################....",
    "..#################.....",
    "...###############......",
    "...#####...#####........",
    "...####.....####........",
    "...###......###.........",
    "..####......####........",
    "..###.......#####.......",
)

_DINO_RUN_B = (
    "............########....",
    "...........##########...",
    "...........###.######...",
    "...........##########...",
    "...........###########..",
    "...........###########..",
    "...........#########....",
    "...........######.......",
    ".......rrrr#######......",
    "........rrr########.....",
    ".....###############....",
    "...##################...",
    "..####################..",
    ".#####################..",
    "#######################.",
    "######################..",
    ".###################....",
    "..#################.....",
    "...###############......",
    "...#####...#####........",
    "....###.....####........",
    "...####......###........",
    "...###.......####.......",
    "...........#####........",
)

_DINO_DUCK_A = (
    "....................#######.",
    "...................########.",
    "...................###.####.",
    "...................########.",
    "...................#########",
    ".....######################.",
    "...########################.",
    ".##########################.",
    "###########################.",
    ".#########################..",
    "..#######################...",
    "...#####...#####............",
    "..####......####............",
    ".####.......#####...........",
)

_DINO_DUCK_B = (
    "....................#######.",
    "...................########.",
    "...................###.####.",
    "...................########.",
    "...................#########",
    ".....######################.",
    "...########################.",
    ".##########################.",
    "###########################.",
    ".#########################..",
    "..#######################...",
    "....####...#####............",
    "...####.....####............",
    "..####......#####...........",
)

_CACTUS_SMALL = (
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "#..+#+...",
    "+..+#+..#",
    "#..+#+..+",
    "##.+#+.+#",
    ".#######.",
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "...+#+...",
    "...+#+...",
)

_CACTUS_BIG = (
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+..#..",
    "....+#+..#..",
    "....+#+..+..",
    "....+#+..+..",
    ".#..+#+..#..",
    ".#..+#+..#..",
    ".#..+#+..#..",
    ".+..+#+.+#..",
    ".#..+#+.#...",
    ".#..+#+.#...",
    ".##########.",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
    "....+#+.....",
)

_BIRD_UP = (
    "........#####.....",
    ".......#######....",
    "......#########...",
    ".....###########..",
    "....############..",
    "....###########...",
    "....##########....",
    "rr###+####+###+...",
    ".#############....",
    "...##########.....",
    "....########......",
    ".....#####........",
    "......###.........",
    ".......#..........",
)

_BIRD_DOWN = (
    "..................",
    "..................",
    "........#####.....",
    ".......#######....",
    "......#########...",
    ".....###########..",
    "....############..",
    "rr###+####+###+...",
    ".#############....",
    "..############....",
    "...####..####.....",
    "....###...###.....",
    "....##.....##.....",
    "....#.......#.....",
)

_CLOUD = (
    ".........#####........",
    ".......#########......",
    ".....############.....",
    "...###############....",
    "..#################...",
    ".###################..",
    "#####################.",
    "..##################..",
)

_ART_PALETTES = {
    "dino": {"#": INK_COLOR, "r": SCARF_COLOR},
    "dino_duck": {"#": INK_COLOR, "r": SCARF_COLOR},
    "cactus": {"#": CACTUS_DARK, "+": CACTUS_LIGHT},
    "bird": {"#": BIRD_DARK, "+": BIRD_LIGHT, "r": BIRD_BEAK},
    "cloud": {"#": CLOUD_COLOR},
}


def _pixel_surface(rows: Sequence[str], palette: Mapping[str, tuple[int, int, int]], scale: int = PIXEL) -> pygame.Surface:
    """Converte uma matriz de caracteres em uma ``Surface`` com transparência.

    Cada caractere igual a ``"."`` fica transparente; os demais são pintados
    com a cor correspondente em ``palette``. A matriz precisa ser retangular.
    """
    if not rows:
        raise ValueError("A arte precisa ter ao menos uma linha.")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError("Todas as linhas da arte precisam ter o mesmo tamanho.")
    surface = pygame.Surface((width * scale, len(rows) * scale), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char == ".":
                continue
            color = palette.get(char)
            if color is None:
                raise ValueError(f"Caractere de arte desconhecido: {char!r}")
            surface.fill(color, (x * scale, y * scale, scale, scale))
    return surface


# ---------------------------------------------------------------------------
# Estruturas públicas e internas
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GameEvent:
    """Um evento ocorrido durante a partida.

    Attributes:
        name: Nome do evento (veja a lista no docstring do módulo).
        frame: Número do quadro de simulação em que o evento ocorreu.
        time: Tempo de jogo, em segundos, no momento do evento.
        data: Detalhes específicos do evento (por exemplo, ``cause``).
    """

    name: str
    frame: int
    time: float
    data: dict[str, Any]


@dataclass
class _Obstacle:
    """Obstáculo ativo na tela, com caixa de colisão já calculada."""

    kind: str
    variant: str
    x: float
    y: float
    width: int
    height: int
    surfaces: tuple[pygame.Surface, ...]
    offset_x: int
    offset_y: int
    passed: bool = False

    def rect(self) -> pygame.Rect:
        """Retorna a caixa de colisão inteira do obstáculo."""
        return pygame.Rect(round(self.x), round(self.y), self.width, self.height)


_KEYBOARD_TO_NAME = {
    pygame.K_UP: "K_UP",
    pygame.K_DOWN: "K_DOWN",
}

# Faixas de colisão dos pássaros (topo da caixa, em pixels).
_BIRD_Y = {"low": 192, "mid": 158, "high": 126}


def _lerp(a: float, b: float, t: float) -> float:
    """Interpolação linear simples entre ``a`` e ``b``."""
    return a + (b - a) * t


class Dino:
    """Jogo do dino controlável por teclado e por código.

    A instância mantém todo o estado da partida (posição, obstáculos, pontos,
    tempo, eventos e teclas). O jeito mais simples de jogar é::

        import dino

        jogo = dino.Dino()
        jogo.play()

    Para controlar por código, use ``K_UP``/``K_DOWN`` e :meth:`step`, ou
    passe um ``controller`` para :meth:`play`. Em ambos os casos o estado
    pode ser consultado a qualquer momento por propriedades como
    :attr:`score`, :attr:`elapsed_time`, :attr:`game_over` e
    :attr:`game_over_cause`, pelo histórico :attr:`events` ou pelo
    dicionário retornado por :meth:`get_state`.

    Attributes:
        K_UP: Tecla virtual de pulo (``bool``). Pode ser lida e escrita.
        K_DOWN: Tecla virtual de abaixar/cair rápido (``bool``). Pode ser
            lida e escrita.

    Args:
        fps: Quadros por segundo do modo visual e do passo de simulação
            (inteiro entre 30 e 240; o padrão é 60).
        seed: Semente opcional do gerador de obstáculos.
        headless: Se ``True``, nenhuma janela é criada; use :meth:`step`
            para simular. Nesse modo :meth:`play` não é permitido.
    """

    SUPPORTED_KEYS: tuple[str, ...] = ("K_UP", "K_DOWN")

    def __init__(
        self,
        *,
        fps: int = FPS,
        seed: int | None = None,
        headless: bool = False,
    ) -> None:
        if isinstance(fps, bool) or not isinstance(fps, int) or not 30 <= fps <= 240:
            raise ValueError("fps precisa ser um inteiro entre 30 e 240.")
        self._fps = fps
        self._dt = 1.0 / fps
        self._headless = bool(headless)
        self._rng = random.Random(seed)

        self._window: pygame.Surface | None = None
        self._window_open = False
        self._running = True
        self._kb_down: set[str] = set()
        self._api_down: set[str] = set()
        self._prev_keys: dict[str, bool] = {name: False for name in self.SUPPORTED_KEYS}
        self._fresh: dict[str, bool] = {name: False for name in self.SUPPORTED_KEYS}

        self._high_score = 0
        self._events: list[GameEvent] = []
        self._obstacles: list[_Obstacle] = []
        self._canvas = pygame.Surface((WIDTH, HEIGHT))

        pygame.font.init()
        self._build_visuals()
        self.reset()

    # ------------------------------------------------------------------
    # Teclas e proteção do espaço de nomes K_*
    # ------------------------------------------------------------------

    def __setattr__(self, name: str, value: Any) -> None:
        """Impede criar atributos ``K_*`` que o jogo não utiliza."""
        if name.startswith("K_") and name not in self.SUPPORTED_KEYS:
            validas = ", ".join(self.SUPPORTED_KEYS)
            raise AttributeError(
                f"Tecla não suportada: {name!r}. Este jogo usa apenas: {validas}."
            )
        super().__setattr__(name, value)

    def __getattr__(self, name: str) -> Any:
        """Dá uma mensagem clara ao ler uma tecla ``K_*`` inexistente."""
        if name.startswith("K_"):
            validas = ", ".join(self.SUPPORTED_KEYS)
            raise AttributeError(
                f"Tecla não suportada: {name!r}. Este jogo usa apenas: {validas}."
            )
        raise AttributeError(f"{type(self).__name__!r} não tem o atributo {name!r}.")

    @property
    def K_UP(self) -> bool:
        """Tecla de pulo. ``True`` enquanto pressionada (teclado ou código)."""
        return "K_UP" in self._kb_down or "K_UP" in self._api_down

    @K_UP.setter
    def K_UP(self, pressed: bool) -> None:
        self._set_virtual_key("K_UP", pressed)

    @property
    def K_DOWN(self) -> bool:
        """Tecla de abaixar. ``True`` enquanto pressionada (teclado ou código)."""
        return "K_DOWN" in self._kb_down or "K_DOWN" in self._api_down

    @K_DOWN.setter
    def K_DOWN(self, pressed: bool) -> None:
        self._set_virtual_key("K_DOWN", pressed)

    def _set_virtual_key(self, name: str, pressed: bool) -> None:
        """Liga ou desliga uma tecla virtual sem interferir no teclado físico."""
        if bool(pressed):
            self._api_down.add(name)
        else:
            self._api_down.discard(name)

    def _key_is_down(self, name: str) -> bool:
        """Retorna o estado combinado (teclado físico OU tecla virtual)."""
        return name in self._kb_down or name in self._api_down

    def _refresh_keys(self) -> None:
        """Calcula o estado atual das teclas e quais acabaram de ser pressionadas."""
        current = {name: self._key_is_down(name) for name in self.SUPPORTED_KEYS}
        self._fresh = {
            name: current[name] and not self._prev_keys[name]
            for name in self.SUPPORTED_KEYS
        }
        self._prev_keys = current

    # ------------------------------------------------------------------
    # Leitura do estado
    # ------------------------------------------------------------------

    @property
    def fps(self) -> int:
        """Quadros por segundo configurados."""
        return self._fps

    @property
    def dt(self) -> float:
        """Duração de um quadro de simulação, em segundos."""
        return self._dt

    @property
    def headless(self) -> bool:
        """``True`` quando a instância foi criada sem janela."""
        return self._headless

    @property
    def running(self) -> bool:
        """``True`` enquanto a sessão não foi encerrada por ESC, janela ou ``close()``."""
        return self._running

    @property
    def frame(self) -> int:
        """Quantidade de quadros de simulação desde o último reset."""
        return self._frame

    @property
    def score(self) -> int:
        """Pontuação atual (congelada após o fim de jogo)."""
        return self._score

    @property
    def high_score(self) -> int:
        """Maior pontuação alcançada nesta instância, incluindo partidas anteriores."""
        return self._high_score

    @property
    def elapsed_time(self) -> float:
        """Tempo de jogo em segundos (congelado após o fim de jogo)."""
        return self._elapsed_time

    @property
    def speed(self) -> float:
        """Velocidade horizontal do cenário, em pixels por segundo."""
        return self._speed

    @property
    def game_over(self) -> bool:
        """``True`` se a partida atual terminou por colisão."""
        return self._game_over

    @property
    def game_over_cause(self) -> str | None:
        """Tipo do obstáculo da colisão: ``"cactus"``, ``"bird"`` ou ``None``."""
        return self._game_over_cause

    @property
    def game_over_variant(self) -> str | None:
        """Variante do obstáculo da colisão (ex.: ``"small_2"``, ``"low"``) ou ``None``."""
        return self._game_over_variant

    @property
    def on_ground(self) -> bool:
        """``True`` quando o dino está apoiado no chão."""
        return self._on_ground

    @property
    def is_ducking(self) -> bool:
        """``True`` quando o dino está abaixado no chão."""
        return self._ducking

    @property
    def events(self) -> tuple[GameEvent, ...]:
        """Tupla com os eventos ocorridos desde o último reset."""
        return tuple(self._events)

    @property
    def last_event(self) -> GameEvent | None:
        """Último evento emitido, ou ``None`` se o histórico estiver vazio."""
        return self._events[-1] if self._events else None

    def clear_events(self) -> None:
        """Esvazia o histórico de eventos sem alterar a partida."""
        self._events.clear()

    def get_state(self) -> dict[str, Any]:
        """Retorna um retrato independente do estado atual do jogo.

        O dicionário contém ``frame``, ``elapsed_time``, ``score``,
        ``high_score``, ``speed``, ``game_over``, ``game_over_cause``,
        ``game_over_variant``, ``keys``, ``dino`` e ``obstacles``. As
        coordenadas de ``dino`` e ``obstacles`` são as caixas de colisão;
        ``dx`` em cada obstáculo é a distância horizontal até a borda
        esquerda da caixa do dino (negativa se o obstáculo já passou).
        """
        dino_rect = self._dino_rect()
        obstacles = []
        for obs in self._obstacles:
            rect = obs.rect()
            obstacles.append(
                {
                    "kind": obs.kind,
                    "variant": obs.variant,
                    "x": rect.left,
                    "y": rect.top,
                    "width": rect.width,
                    "height": rect.height,
                    "dx": round(obs.x - dino_rect.left, 2),
                }
            )
        return {
            "frame": self._frame,
            "elapsed_time": self._elapsed_time,
            "score": self._score,
            "high_score": self._high_score,
            "speed": self._speed,
            "game_over": self._game_over,
            "game_over_cause": self._game_over_cause,
            "game_over_variant": self._game_over_variant,
            "keys": {"K_UP": self.K_UP, "K_DOWN": self.K_DOWN},
            "dino": {
                "x": dino_rect.left,
                "y": dino_rect.top,
                "width": dino_rect.width,
                "height": dino_rect.height,
                "feet_y": self._dino_feet_y,
                "on_ground": self._on_ground,
                "ducking": self._ducking,
                "velocity_y": self._vy,
            },
            "obstacles": tuple(obstacles),
        }

    # ------------------------------------------------------------------
    # Início, reinício e encerramento
    # ------------------------------------------------------------------

    def reset(self, *, seed: int | None = None) -> None:
        """Reinicia a partida e limpa o histórico de eventos.

        A maior pontuação (:attr:`high_score`) é preservada. Sem ``seed``, o
        gerador aleatório continua de onde parou; com ``seed``, a sequência
        de obstáculos recomeça de forma reproduzível. As teclas virtuais são
        liberadas; teclas físicas ainda pressionadas continuam valendo, mas
        não contam como um novo toque.

        Args:
            seed: Semente opcional para recriar o gerador aleatório.
        """
        if seed is not None:
            self._rng = random.Random(seed)

        self._frame = 0
        self._elapsed_time = 0.0
        self._distance = 0.0
        self._speed = START_SPEED
        self._speed_level = 0
        self._score = 0

        self._game_over = False
        self._game_over_cause: str | None = None
        self._game_over_variant: str | None = None

        self._dino_feet_y = float(GROUND_Y)
        self._vy = 0.0
        self._on_ground = True
        self._ducking = False

        self._obstacles = []
        self._events = []
        self._api_down.clear()
        self._prev_keys = {name: name in self._kb_down for name in self.SUPPORTED_KEYS}
        self._fresh = {name: False for name in self.SUPPORTED_KEYS}
        self._spawn_remaining = self._rng.uniform(0.65, 1.0)
        self._running = True

    def restart(self, *, seed: int | None = None) -> None:
        """Sinônimo de :meth:`reset` para reiniciar a partida."""
        self.reset(seed=seed)

    def close(self) -> None:
        """Encerra a sessão e fecha a janela, se houver."""
        self._running = False
        self._close_window()

    # ------------------------------------------------------------------
    # Entrada e laços de jogo
    # ------------------------------------------------------------------

    def _pump_events(self) -> None:
        """Processa eventos do pygame quando existe uma janela aberta."""
        if not self._window_open:
            return
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self._running = False
                else:
                    name = _KEYBOARD_TO_NAME.get(event.key)
                    if name is not None:
                        self._kb_down.add(name)
            elif event.type == pygame.KEYUP:
                name = _KEYBOARD_TO_NAME.get(event.key)
                if name is not None:
                    self._kb_down.discard(name)
            elif event.type == getattr(pygame, "WINDOWFOCUSLOST", -1):
                self._kb_down.clear()
        if not self._running:
            self._close_window()

    def play(self, controller: Callable[["Dino"], bool | None] | None = None) -> None:
        """Abre a janela e executa uma partida até ela terminar ou ser fechada.

        Sem ``controller``, o jogo é humano: as setas controlam o dino e um
        novo toque em ``UP`` reinicia após uma colisão. Com ``controller``, a
        função é chamada uma vez por quadro, antes da simulação; ela pode ler
        o estado, alterar ``K_UP``/``K_DOWN``, chamar :meth:`restart` e
        retornar ``False`` para encerrar o loop. Nesse modo o reinício é
        explícito (via ``restart()`` ou pelo próprio código cliente).

        A partida sempre começa do zero (``reset()``) e a janela é fechada ao
        final. Não disponível quando ``headless=True``.

        Args:
            controller: Função opcional ``controller(jogo) -> bool | None``.
                Retornar exatamente ``False`` interrompe o loop.

        Raises:
            RuntimeError: Se a instância foi criada sem janela (headless).
            TypeError: Se ``controller`` não for chamável nem ``None``.
        """
        if self._headless:
            raise RuntimeError(
                "play() precisa de janela; esta instância foi criada com headless=True. "
                "Use step() para simular."
            )
        if controller is not None and not callable(controller):
            raise TypeError("controller precisa ser uma função ou None.")

        self.reset()
        self._ensure_window()
        clock = pygame.time.Clock()
        try:
            while self._running:
                self._pump_events()
                if not self._running:
                    break

                if controller is not None:
                    if controller(self) is False:
                        break
                    self._advance_frame()
                else:
                    self._refresh_keys()
                    if self._game_over:
                        if self._fresh["K_UP"]:
                            self.reset()
                    else:
                        self._advance_frame(keys_ready=True)

                self._present()
                clock.tick(self._fps)
        finally:
            self._close_window()
            self._running = False

    def step(self, render: bool | None = None) -> None:
        """Avança exatamente um quadro de simulação.

        Lê as teclas físicas (se houver janela), aplica as teclas virtuais e,
        se a partida não terminou, atualiza física, obstáculos, pontos e
        eventos. Após o fim de jogo o estado permanece congelado até
        :meth:`reset`; ``step`` apenas continua processando a janela/teclas e
        redesenhando.

        Args:
            render: ``True`` desenha e atualiza a janela; ``False`` só simula.
                ``None`` (padrão) desenha quando a instância não é headless.
                Em modo headless o desenho vai apenas para a superfície
                interna, sem abrir janela.
        """
        if not self._running:
            return

        do_render = (not self._headless) if render is None else bool(render)
        if do_render and not self._headless:
            self._ensure_window()
        if self._window_open:
            self._pump_events()
            if not self._running:
                return

        self._advance_frame()

        if do_render:
            self._present()

    def render(self) -> pygame.Surface:
        """Desenha o estado atual e retorna a superfície lógica de 900x300.

        Fora do modo headless, abre a janela se necessário e a atualiza. Em
        modo headless, apenas pinta a superfície interna.
        """
        if not self._headless:
            self._ensure_window()
        self._draw_frame()
        if self._window_open and self._window is not None:
            self._window.blit(self._canvas, (0, 0))
            pygame.display.flip()
        return self._canvas

    def _advance_frame(self, *, keys_ready: bool = False) -> None:
        """Atualiza um quadro de simulação; não desenha."""
        if not keys_ready:
            self._refresh_keys()
        if self._game_over:
            return
        self._simulate()

    def _emit(self, name: str, data: dict[str, Any] | None = None) -> None:
        """Registra um evento no quadro e no tempo atuais."""
        self._events.append(
            GameEvent(
                name=name,
                frame=self._frame,
                time=self._elapsed_time,
                data=dict(data) if data else {},
            )
        )

    # ------------------------------------------------------------------
    # Simulação
    # ------------------------------------------------------------------

    def _dino_rect(self) -> pygame.Rect:
        """Caixa de colisão do dino na pose atual (em pé ou abaixado)."""
        feet = round(self._dino_feet_y)
        if self._ducking:
            return pygame.Rect(DINO_X + 3, feet - 22, 50, 22)
        return pygame.Rect(DINO_X + 11, feet - 43, 30, 43)

    def _simulate(self) -> None:
        """Aplica um passo de física, obstáculos, pontuação e colisões."""
        dt = self._dt
        self._frame += 1
        self._elapsed_time = self._frame / self._fps

        # 1. Pulo: só conta a transição de solto para pressionado.
        if self._fresh["K_UP"] and self._on_ground:
            self._vy = -JUMP_SPEED
            self._on_ground = False
            self._emit("jump")

        # 2. Gravidade, queda rápida com K_DOWN e pouso.
        if not self._on_ground:
            gravity = GRAVITY * (FAST_FALL_FACTOR if self.K_DOWN else 1.0)
            self._vy += gravity * dt
            self._dino_feet_y += self._vy * dt
            if self._dino_feet_y >= GROUND_Y:
                self._dino_feet_y = float(GROUND_Y)
                self._vy = 0.0
                self._on_ground = True
                self._emit("land")
        else:
            self._vy = 0.0
            self._dino_feet_y = float(GROUND_Y)

        # 3. Abaixar: só é possível estando no chão.
        wants_duck = self._on_ground and self.K_DOWN
        if wants_duck != self._ducking:
            self._ducking = wants_duck
            self._emit("duck_start" if wants_duck else "duck_end")

        # 4. Distância percorrida, pontos e aumento de velocidade.
        self._distance += self._speed * dt
        new_score = int(self._distance / SCORE_DISTANCE)
        if new_score != self._score:
            self._score = new_score
            level = self._score // SPEED_SCORE_STEP
            if level > self._speed_level:
                self._speed_level = level
                new_speed = min(MAX_SPEED, START_SPEED + level * SPEED_STEP)
                if new_speed > self._speed:
                    self._speed = new_speed
                    self._emit(
                        "speed_increase",
                        {"speed": new_speed, "score": self._score},
                    )
            if self._score > self._high_score:
                self._high_score = self._score

        # 5. Move os obstáculos e descarta os que já saíram pela esquerda.
        for obs in self._obstacles:
            obs.x -= self._speed * dt
        self._obstacles = [o for o in self._obstacles if o.x + o.width > -40]

        # 6. Gera novos obstáculos em intervalos de tempo aleatórios.
        self._spawn_remaining -= dt
        if self._spawn_remaining <= 0:
            self._spawn_obstacle()
            difficulty = (self._speed - START_SPEED) / (MAX_SPEED - START_SPEED)
            difficulty = min(1.0, max(0.0, difficulty))
            min_gap = _lerp(1.25, 0.82, difficulty)
            max_gap = _lerp(2.05, 1.45, difficulty)
            self._spawn_remaining = self._rng.uniform(min_gap, max_gap)

        # 7. Passagens e colisões.
        dino_rect = self._dino_rect()
        for obs in self._obstacles:
            if not obs.passed and obs.x + obs.width < dino_rect.left:
                obs.passed = True
                self._emit(
                    "obstacle_passed",
                    {"kind": obs.kind, "variant": obs.variant},
                )
            if dino_rect.colliderect(obs.rect()):
                self._game_over = True
                self._game_over_cause = obs.kind
                self._game_over_variant = obs.variant
                self._emit(
                    "collision",
                    {
                        "cause": obs.kind,
                        "variant": obs.variant,
                        "obstacle_x": round(obs.x, 2),
                        "obstacle_y": round(obs.y, 2),
                    },
                )
                self._emit(
                    "game_over",
                    {
                        "cause": obs.kind,
                        "variant": obs.variant,
                        "score": self._score,
                        "elapsed_time": self._elapsed_time,
                    },
                )
                break

    def _spawn_obstacle(self) -> None:
        """Cria um cacto (ou, após certa pontuação, um pássaro) na direita."""
        spawn_visual_x = WIDTH + 12

        if (
            self._score >= BIRD_UNLOCK_SCORE
            and self._rng.random() < BIRD_CHANCE
        ):
            variant = self._rng.choices(
                ("low", "mid", "high"), weights=(0.40, 0.35, 0.25), k=1
            )[0]
            width, height = 30, 20
            offset_x = (self._bird_frames[0].get_width() - width) // 2
            offset_y = (self._bird_frames[0].get_height() - height) // 2
            hit_x = spawn_visual_x + offset_x
            hit_y = float(_BIRD_Y[variant])
            surfaces = self._bird_frames
            kind = "bird"
        else:
            variants = ("small_1", "small_2", "small_3", "big_1", "big_2")
            weights = (0.30, 0.24, 0.10, 0.24, 0.12)
            variant = self._rng.choices(variants, weights=weights, k=1)[0]
            surface = self._cactus_surfaces[variant]
            width = surface.get_width() - 4
            height = surface.get_height() - 2
            offset_x, offset_y = 2, 2
            hit_x = spawn_visual_x + offset_x
            hit_y = float(GROUND_Y - height)
            surfaces = (surface,)
            kind = "cactus"

        obstacle = _Obstacle(
            kind=kind,
            variant=variant,
            x=float(hit_x),
            y=hit_y,
            width=width,
            height=height,
            surfaces=surfaces,
            offset_x=offset_x,
            offset_y=offset_y,
        )
        self._obstacles.append(obstacle)
        self._emit(
            "obstacle_spawned",
            {
                "kind": kind,
                "variant": variant,
                "x": round(obstacle.x, 2),
                "y": round(obstacle.y, 2),
                "width": width,
                "height": height,
            },
        )

    # ------------------------------------------------------------------
    # Recursos visuais e janela
    # ------------------------------------------------------------------

    def _build_visuals(self) -> None:
        """Cria as fontes, os sprites e os cenários pré-renderizados."""
        self._build_fonts()

        dino_palette = _ART_PALETTES["dino"]
        self._dino_run = (
            _pixel_surface(_DINO_RUN_A, dino_palette),
            _pixel_surface(_DINO_RUN_B, dino_palette),
        )
        self._dino_duck = (
            _pixel_surface(_DINO_DUCK_A, dino_palette),
            _pixel_surface(_DINO_DUCK_B, dino_palette),
        )

        cactus_palette = _ART_PALETTES["cactus"]
        small = _pixel_surface(_CACTUS_SMALL, cactus_palette)
        big = _pixel_surface(_CACTUS_BIG, cactus_palette)

        def cluster(parts: Sequence[pygame.Surface], gap: int = 4) -> pygame.Surface:
            """Junta sprites lado a lado, alinhados pelo pé, com espaçamento fixo."""
            total_w = sum(p.get_width() for p in parts) + gap * (len(parts) - 1)
            height = max(p.get_height() for p in parts)
            joined = pygame.Surface((total_w, height), pygame.SRCALPHA)
            joined.fill((0, 0, 0, 0))
            x = 0
            for part in parts:
                joined.blit(part, (x, height - part.get_height()))
                x += part.get_width() + gap
            return joined

        self._cactus_surfaces: dict[str, pygame.Surface] = {
            "small_1": small,
            "small_2": cluster((small, small)),
            "small_3": cluster((small, small, small)),
            "big_1": big,
            "big_2": cluster((big, big)),
        }

        bird_palette = _ART_PALETTES["bird"]
        self._bird_frames = (
            _pixel_surface(_BIRD_UP, bird_palette),
            _pixel_surface(_BIRD_DOWN, bird_palette),
        )
        self._cloud_surface = _pixel_surface(_CLOUD, _ART_PALETTES["cloud"])
        self._backdrop = self._render_backdrop()
        self._ground_tile = self._render_ground_tile()

    def _build_fonts(self) -> None:
        """Carrega as fontes monoespaçadas usadas na interface."""
        self._font_hud = pygame.font.SysFont("monospace", 22, bold=True)
        self._font_medium = pygame.font.SysFont("monospace", 19, bold=True)
        self._font_small = pygame.font.SysFont("monospace", 15)
        self._font_title = pygame.font.SysFont("monospace", 42, bold=True)

    def _render_backdrop(self) -> pygame.Surface:
        """Desenha céu, sol e dunas (fundo estático)."""
        backdrop = pygame.Surface((WIDTH, HEIGHT))
        backdrop.fill(SKY_COLOR)

        sun_center = (716, 86)
        pygame.draw.circle(backdrop, SUN_HALO_COLOR, sun_center, 54)
        pygame.draw.circle(backdrop, SUN_COLOR, sun_center, 39)

        def dune_layer(
            color: tuple[int, int, int],
            base_y: float,
            amplitude: float,
            wavelength: float,
            phase: float,
        ) -> None:
            points: list[tuple[int, int]] = [(0, GROUND_Y)]
            for x in range(0, WIDTH + 12, 12):
                y = (
                    base_y
                    - amplitude * math.sin(x / wavelength + phase)
                    - 0.35 * amplitude * math.sin(x / (wavelength * 0.41) + phase * 1.7)
                )
                points.append((x, int(round(min(y, GROUND_Y)))))
            points.extend([(WIDTH, GROUND_Y), (0, GROUND_Y)])
            pygame.draw.polygon(backdrop, color, points)

        dune_layer(DUNE_FAR_COLOR, 221.0, 16.0, 250.0, 0.6)
        dune_layer(DUNE_NEAR_COLOR, 234.0, 11.0, 175.0, 2.3)
        return backdrop

    def _render_ground_tile(self) -> pygame.Surface:
        """Cria um tile de 300 px com pedrinhas e riscos do chão."""
        tile = pygame.Surface((_GROUND_TILE, HEIGHT - GROUND_Y), pygame.SRCALPHA)
        tile.fill((0, 0, 0, 0))
        marks = (
            (8, 5, 7, 2),
            (31, 2, 19, 2),
            (52, 9, 11, 2),
            (88, 3, 30, 2),
            (104, 6, 5, 2),
            (141, 2, 14, 2),
            (160, 8, 24, 3),
            (194, 4, 8, 2),
            (213, 2, 37, 2),
            (230, 7, 16, 2),
            (266, 3, 6, 2),
            (281, 5, 29, 2),
        )
        for x, w, y, h in marks:
            tile.fill(GROUND_DETAIL, (x, y, w, h))
        return tile

    def _ensure_window(self) -> None:
        """Inicializa o vídeo do pygame e cria a janela, se ainda não existir."""
        if self._headless:
            return
        if not pygame.font.get_init():
            pygame.font.init()
            self._build_fonts()
        if not pygame.display.get_init():
            pygame.display.init()
        if self._window is None or not self._window_open:
            self._window = pygame.display.set_mode((WIDTH, HEIGHT))
            pygame.display.set_caption("Dino — jogo observável")
            self._window_open = True

    def _close_window(self) -> None:
        """Fecha a janela e limpa teclas físicas que poderiam ficar presas."""
        self._window = None
        self._window_open = False
        self._kb_down.clear()
        if pygame.display.get_init():
            pygame.display.quit()

    def _present(self) -> None:
        """Desenha o quadro na superfície lógica e o apresenta, se houver janela."""
        self._draw_frame()
        if self._window_open and self._window is not None:
            self._window.blit(self._canvas, (0, 0))
            pygame.display.flip()

    # ------------------------------------------------------------------
    # Desenho do quadro
    # ------------------------------------------------------------------

    def _draw_frame(self) -> None:
        """Compõe um quadro completo na superfície lógica ``_canvas``."""
        canvas = self._canvas
        canvas.blit(self._backdrop, (0, 0))
        self._draw_clouds(canvas)
        self._draw_ground(canvas)
        self._draw_obstacles(canvas)
        self._draw_dino(canvas)
        self._draw_hud(canvas)
        if self._game_over:
            self._draw_game_over(canvas)
        else:
            self._draw_hint(canvas)

    def _draw_clouds(self, canvas: pygame.Surface) -> None:
        """Desenha nuvens que derivam lentamente com a distância percorrida."""
        span = WIDTH + 140
        cloud = self._cloud_surface
        for base_x, y in ((84, 52), (322, 92), (548, 42), (790, 104)):
            x = (base_x - self._distance * 0.045) % span - 70
            canvas.blit(cloud, (round(x), y))

    def _draw_ground(self, canvas: pygame.Surface) -> None:
        """Desenha a linha do chão e o piso texturizado em rolagem contínua."""
        pygame.draw.rect(canvas, GROUND_COLOR, (0, GROUND_Y, WIDTH, 2))
        offset = int(self._distance) % _GROUND_TILE
        x = -offset
        while x < WIDTH:
            canvas.blit(self._ground_tile, (x, GROUND_Y))
            x += _GROUND_TILE

    def _draw_obstacles(self, canvas: pygame.Surface) -> None:
        """Desenha todos os obstáculos ativos, animando as asas dos pássaros."""
        wing_frame = int(self._elapsed_time * 9) % 2
        for obs in self._obstacles:
            if len(obs.surfaces) > 1:
                surface = obs.surfaces[wing_frame % len(obs.surfaces)]
            else:
                surface = obs.surfaces[0]
            canvas.blit(
                surface,
                (round(obs.x) - obs.offset_x, round(obs.y) - obs.offset_y),
            )

    def _draw_dino(self, canvas: pygame.Surface) -> None:
        """Desenha o dino na pose e no quadro de animação adequados."""
        feet = round(self._dino_feet_y)
        if self._ducking:
            frame = int(self._elapsed_time / 0.09) % 2
            surface = self._dino_duck[frame]
        else:
            frame = int(self._elapsed_time / 0.09) % 2 if self._on_ground else 0
            surface = self._dino_run[frame]
        canvas.blit(surface, (DINO_X, feet - surface.get_height()))

    def _draw_hud(self, canvas: pygame.Surface) -> None:
        """Desenha recorde e pontuação no canto superior direito."""
        score_surface = self._font_hud.render(f"{self._score:05d}", True, INK_COLOR)
        score_rect = score_surface.get_rect(topright=(WIDTH - 28, 16))
        canvas.blit(score_surface, score_rect)

        hi_surface = self._font_hud.render(f"HI {self._high_score:05d}", True, INK_SOFT_COLOR)
        hi_rect = hi_surface.get_rect(topright=(score_rect.left - 20, 16))
        canvas.blit(hi_surface, hi_rect)

    def _draw_hint(self, canvas: pygame.Surface) -> None:
        """Mostra a dica de controles na faixa inferior."""
        text = self._font_small.render(
            "UP pular    DOWN abaixar    ESC sair", True, INK_SOFT_COLOR
        )
        pill = text.get_rect(midbottom=(WIDTH // 2, HEIGHT - 9)).inflate(22, 8)
        pygame.draw.rect(canvas, SKY_COLOR, pill, border_radius=7)
        canvas.blit(text, text.get_rect(center=pill.center))

    def _draw_game_over(self, canvas: pygame.Surface) -> None:
        """Desenha o cartão central de fim de jogo com causa e estatísticas."""
        card_w, card_h = 430, 158
        card_x = (WIDTH - card_w) // 2
        card_y = 48

        pygame.draw.rect(
            canvas, SHADOW_COLOR, (card_x + 5, card_y + 6, card_w, card_h), border_radius=14
        )
        pygame.draw.rect(canvas, CARD_COLOR, (card_x, card_y, card_w, card_h), border_radius=14)
        pygame.draw.rect(
            canvas, INK_COLOR, (card_x, card_y, card_w, card_h), width=3, border_radius=14
        )

        center_x = WIDTH // 2
        title = self._font_title.render("GAME OVER", True, INK_COLOR)
        canvas.blit(title, title.get_rect(center=(center_x, card_y + 32)))

        if self._game_over_cause == "cactus":
            cause_text = "Bateu em um cacto"
        elif self._game_over_cause == "bird":
            cause_text = "Bateu em um pássaro"
        else:
            cause_text = "Fim de jogo"
        cause = self._font_medium.render(cause_text, True, INK_COLOR)
        canvas.blit(cause, cause.get_rect(center=(center_x, card_y + 72)))

        stats_text = f"Pontos {self._score}  |  Tempo {self._elapsed_time:.1f} s"
        stats = self._font_small.render(stats_text, True, INK_SOFT_COLOR)
        canvas.blit(stats, stats.get_rect(center=(center_x, card_y + 100)))

        restart = self._font_medium.render(
            "Pressione UP para reiniciar", True, SCARF_COLOR
        )
        canvas.blit(restart, restart.get_rect(center=(center_x, card_y + 132)))


def main() -> None:
    """Ponto de entrada para executar o arquivo diretamente: ``python dino.py``."""
    jogo = Dino()
    try:
        jogo.play()
    finally:
        jogo.close()


if __name__ == "__main__":
    main()

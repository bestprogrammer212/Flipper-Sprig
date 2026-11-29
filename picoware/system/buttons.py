import board

BUTTON_NONE = -1

BUTTON_UP = 0
BUTTON_DOWN = 1
BUTTON_LEFT = 2
BUTTON_RIGHT = 3
BUTTON_CENTER = 4
BUTTON_OK = 4
BUTTON_BACK = 5
BUTTON_J = 6
BUTTON_K = 7
BUTTON_HOME = BUTTON_BACK

BUTTON_W = BUTTON_UP
BUTTON_S = BUTTON_DOWN
BUTTON_A = BUTTON_LEFT
BUTTON_D = BUTTON_RIGHT
BUTTON_I = BUTTON_OK
BUTTON_L = BUTTON_BACK

BUTTON_PINS = {
    "W": board.GP5,
    "A": board.GP6,
    "S": board.GP7,
    "D": board.GP8,
    "I": board.GP12,
    "J": board.GP13,
    "K": board.GP14,
    "L": board.GP15,
}

NAME_TO_CODE = {
    "W": BUTTON_UP,
    "S": BUTTON_DOWN,
    "A": BUTTON_LEFT,
    "D": BUTTON_RIGHT,
    "I": BUTTON_OK,
    "L": BUTTON_BACK,
    "J": BUTTON_J,
    "K": BUTTON_K,
}

CODE_TO_NAME = {v: k for k, v in NAME_TO_CODE.items()}

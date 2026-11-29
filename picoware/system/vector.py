class Vector:
    def __init__(self, x=0, y=0):
        self.x = x
        self.y = y

    @classmethod
    def from_val(cls, value):
        if isinstance(value, tuple):
            return cls(*value)
        if isinstance(value, cls):
            return value
        raise TypeError("Expected a tuple or a Vector.")

    def __add__(self, other):
        other = Vector.from_val(other)
        return Vector(self.x + other.x, self.y + other.y)

    def __mul__(self, scalar):
        return Vector(self.x * scalar, self.y * scalar)

    __rmul__ = __mul__

    def __eq__(self, other):
        other = Vector.from_val(other)
        return self.x == other.x and self.y == other.y

    def __repr__(self):
        return "Vector(%r, %r)" % (self.x, self.y)


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1.0 - (1.0 - p) ** 3

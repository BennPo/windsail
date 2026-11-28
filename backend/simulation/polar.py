import numpy as np

class Polar:
    def __init__(self, r, theta):
        self.r = r
        self.theta = theta

    def to_cartesian(self):
        x = self.r * np.cos(self.theta)
        y = self.r * np.sin(self.theta)
        return x, y

    @staticmethod
    def from_cartesian(x, y):
        r = np.sqrt(x**2 + y**2)
        theta = np.arctan2(y, x)
        return Polar(r, theta)

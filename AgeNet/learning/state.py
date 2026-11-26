import numpy as np

from typing import TYPE_CHECKING
if TYPE_CHECKING: from AgeNet.core import Agent


class StateExtractor:
    # ---------------------------------------------------------------------------------------
    def __init__(self, agent: "Agent"):
        self.agent = agent

    # ---------------------------------------------------------------------------------------
    def mystate(self) -> np.ndarray:
        k = len(self.agent.bidirectional_neighbors)

        _, d_max = max(self.agent.incoming_neighbors, key=lambda x: x[1], default=(None, self.agent.r))
        rho = (len(self.agent.incoming_neighbors)+1) / (np.pi*d_max**2)
        if len(self.agent.incoming_neighbors) == 0 and rho > 1: rho = 0.1

        return np.array([k, self.agent.r, rho], dtype=np.float32)

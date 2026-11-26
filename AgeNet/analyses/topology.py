import numpy as np

from typing import List
from AgeNet.core import Agent


class NetworkTopology:
    """ The graph the agents see: an edge for every two-way link in `agent.bidirectional_neighbors`. """

    def adjacency(self, agents: List[Agent]) -> np.ndarray:
        N = len(agents)
        A = np.zeros((N, N))

        for i, agent in enumerate(agents):
            for other, _ in agent.bidirectional_neighbors:
                j = agents.index(other) if other in agents else None
                if j is not None: A[i, j] = A[j, i] = 1

        return A

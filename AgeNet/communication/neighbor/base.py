import numpy as np
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Tuple

from typing import TYPE_CHECKING
if TYPE_CHECKING: from AgeNet.core import Agent
Neighbor = Tuple["Agent", float]


# -------------------------------------------------------------------------------------------
@dataclass
class RemoteNeighbor:
    """ A neighbor known only from an external simulator's table (OMNeT++). """
    id: str
    position: np.ndarray
    speed: float
    roadId: str
    distance: float
    last_seen: float
    r: float = float("nan")


# -------------------------------------------------------------------------------------------
class BaseNeighborFinder(ABC):
    """
    Common interface of every "where do the neighbors of an agent come from" strategy:

        GeometricNeighborFinder : COMPUTED from positions and radii   (SimpleEnvironment, SUMO only)
        ObservedNeighborFinder  : MEASURED by OMNeT++ (who really received whose beacon)

    Whichever one you use, the questions and the answers look the same. Three relations, all of them
    lists of (Agent, distance):

        incoming_neighbors     (agent, all_agents)   they -> me    "their message reaches me"       (I hear them)
        outgoing_neighbors     (agent, all_agents)   me -> they    "my message reaches them"        (they hear me)
        bidirectional_neighbors(agent, all_agents)   both ways     incoming AND outgoing
        neighbors              (agent, all_agents)   all three at once: (incoming, outgoing, bidirectional)

    One finder object serves ALL agents: the agent is an argument, not part of the object, so a single
    instance is owned by the simulator, and a finder that needs a per-cycle index (the observed one)
    can keep it in one place.

    `distance` is the distance between the two agents as this finder knows it (geometry: exact now;
    observed: measured by the receiver when the beacon arrived).

    Subclasses implement incoming_neighbors() and outgoing_neighbors(). The rest has a default built
    from those two; override it only to make it cheaper (the geometric finder does).

    One optional capability, because the two worlds are not identical:

        reconnect()   "what if my radius were r?", answered right now. Only geometry can do that
                      (`supports_what_if`); with measured neighbors the effect of a new radius shows
                      up one cycle later, in the next observation.

    A finder only answers "who hears whom". Handing the radii to OMNeT++ is not its business.
    """

    supports_what_if: bool = False

    # ---------------------------------------------------------------------------------------
    @abstractmethod
    def incoming_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        """ Those whose message can reach me. """

    # ---------------------------------------------------------------------------------------
    @abstractmethod
    def outgoing_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        """ Those to whom I can send messages. """

    # ---------------------------------------------------------------------------------------
    def bidirectional_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        """ A link is bidirectional when both agents hear each other. Distances are the incoming ones. """
        incoming = self.incoming_neighbors(agent, all_agents)
        outgoing = self.outgoing_neighbors(agent, all_agents)
        return self._two_way(incoming, outgoing)

    # ---------------------------------------------------------------------------------------
    def neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> Tuple[List[Neighbor], List[Neighbor], List[Neighbor]]:
        """ Returns (incoming, outgoing, bidirectional) """

        incoming  = self.incoming_neighbors(agent, all_agents)
        outgoing  = self.outgoing_neighbors(agent, all_agents)
        connected = self._two_way(incoming, outgoing)

        return incoming, outgoing, connected

    # ---------------------------------------------------------------------------------------
    def reconnect(self, agent: "Agent", incoming: List[Neighbor], r: float) -> List[Neighbor]:
        """
        WHAT-IF: re-filter an already known incoming list against a NEW own radius `r`, right now.
        Only possible when neighbors are computed from geometry (see supports_what_if).
        """
        raise NotImplementedError(
            f"{type(self).__name__} cannot re-evaluate neighbors for a hypothetical radius: with measured "
            f"neighbors the effect of a radius change is only visible in the next observation")

    # ---------------------------------------------------------------------------------------
    @staticmethod
    def _two_way(incoming: List[Neighbor], outgoing: List[Neighbor]) -> List[Neighbor]:
        heard_me = { id(other) for other, _ in outgoing }       # identity of the objects, not Agent.id

        return [ (other, distance) for other, distance in incoming if id(other) in heard_me ]

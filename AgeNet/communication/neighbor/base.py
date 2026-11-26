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

        incoming_neighbors(agent, all_agents)   they -> me    "their message reaches me"       (I hear them)
        outgoing_neighbors(agent, all_agents)   me -> they    "my message reaches them"        (they hear me)
        neighbors         (agent, all_agents)   both ways     returns (incoming, connected)    (incoming AND outgoing)

    One finder object serves ALL agents: the agent is an argument, not part of the object, so a single
    instance can be created outside the agents and injected into them (like the environment), and a
    finder that needs a per-cycle index (the observed one) can keep it in one place.

    `distance` is the distance between the two agents as this finder knows it (geometry: exact now;
    observed: measured by the receiver when the beacon arrived).

    Subclasses implement incoming_neighbors() and outgoing_neighbors(). neighbors() has a default
    built from those two; override it only to make it cheaper (the geometric finder does).

    `supports_what_if` tells whether reconnect() works (see below). The manual simulator
    (AgentsSimulator) needs it, the synchronous one (SynchronousAgentsSimulator) does not.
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

    # ------------------------------------------------------------------
    def bidirectional_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        """ A link is bidirectional when both agents' communication (radii cover the distance between them) """
        incoming = self.incoming_neighbors(agent, all_agents)
        heard_me = { other.id for other, _ in self.outgoing_neighbors(agent, all_agents) }

        connected = [ (other, distance) for other, distance in incoming if other.id in heard_me ]
        return connected

    # ---------------------------------------------------------------------------------------
    def neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> Tuple[List[Neighbor], List[Neighbor], List[Neighbor]]:
        """ Returns (incoming, outgoing, connected) """
        
        incoming  = self.incoming_neighbors(agent, all_agents)
        outgoing  = self.outgoing_neighbors(agent, all_agents)
        connected = self.bidirectional_neighbors(agent, all_agents)
        return incoming, outgoing, connected

    # ---------------------------------------------------------------------------------------
    def reconnect(self, agent: "Agent", incoming: List[Neighbor], r: float) -> List[Neighbor]:
        """
        WHAT-IF: re-filter an already known incoming list against a NEW own radius `r`, right now.
        That is only possible when neighbors are computed from geometry. With measured neighbors the
        effect of a new radius shows up one cycle later (in the next observation), so those finders
        do not offer it.
        """
        raise NotImplementedError(
            f"{type(self).__name__} cannot re-evaluate neighbors for a hypothetical radius: with measured "
            f"neighbors the effect of a radius change is only visible in the next observation")

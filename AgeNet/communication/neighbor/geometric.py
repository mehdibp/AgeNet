import numpy as np
from typing import List, Tuple

from .base import BaseNeighborFinder, Neighbor

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from AgeNet.core import Agent
    from AgeNet.communication.channel import ChannelModel


# Pure geometric neighbor discovery: who is within whose radius, and does an obstacle cut the link.
class GeometricNeighborFinder(BaseNeighborFinder):
    """
    Neighbors are COMPUTED from the positions and radii of all agents. Use it with SimpleEnvironment
    (and SumoEnvironment, which has no network simulator behind it).

    It also owns the model of the medium: if a `channel` and some `obstacles` are given, a two-way link
    (`bidirectional_neighbors` / `neighbors` / `reconnect`) must additionally survive the obstacles
    between the two agents. `incoming_neighbors` and `outgoing_neighbors` stay purely geometric
    (distance inside the radius).

        GeometricNeighborFinder()                                     # no obstacles
        GeometricNeighborFinder(ChannelModel(absorption), obstacles)  # obstacles = environment._build_bounds
    """

    supports_what_if = True

    # ---------------------------------------------------------------------------------------
    def __init__(self, channel: "ChannelModel | None"=None, obstacles=()):
        self.channel   = channel
        self.obstacles = obstacles


    # ---------------------------------------------------------------------------------------
    def outgoing_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        # Those to whom I can send messages
        outgoing_neighbors = []

        for other in all_agents:
            if other is agent: continue

            distance = self._distance(agent, other)

            # If this condition is true, the other agent is in my communication scope
            if distance <= agent.r:
                outgoing_neighbors.append( (other, distance) )

        return outgoing_neighbors

    # ---------------------------------------------------------------------------------------
    def incoming_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        # Those whose message can reach me
        incoming_neighbors = []

        for other in all_agents:
            if other is agent: continue

            distance = self._distance(agent, other)

            # If this condition is true, I am in the other agent's communication scope
            if distance <= other.r:
                incoming_neighbors.append( (other, distance) )

        return incoming_neighbors

    # ------------------------------------------------------------------
    def bidirectional_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        # A link is bidirectional when both agents' communication (radii cover the distance between them)

        incoming  = self.incoming_neighbors(agent, all_agents)
        connected = [ (other, distance) for other, distance in incoming if distance <= agent.r ]
        connected = self._through_obstacles(agent, agent.r, connected)

        return connected
        
    # ---------------------------------------------------------------------------------------
    def neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> Tuple[List[Neighbor], List[Neighbor], List[Neighbor]]:
        # ONE scan for all three lists (the distance is computed once per pair), instead of calling the
        # three methods above, which would scan all agents three times.
        incoming, outgoing, connected = [], [], []

        for other in all_agents:
            if other is agent: continue

            distance = self._distance(agent, other)
            hears_me = distance <= agent.r          # my message reaches him
            i_hear   = distance <= other.r          # his message reaches me

            if i_hear  : incoming.append( (other, distance) )
            if hears_me: outgoing.append( (other, distance) )
            if i_hear and hears_me: connected.append( (other, distance) )

        connected = self._through_obstacles(agent, agent.r, connected)
        return incoming, outgoing, connected

    # ---------------------------------------------------------------------------------------
    def reconnect(self, agent: "Agent", incoming: List[Neighbor], r: float) -> List[Neighbor]:
        """
        Cheaply re-filter an ALREADY-computed incoming list against a (possibly new) own radius r,
        WITHOUT rescanning all agents. Cost is O(degree), not O(N).

        Use this after something changes agent.r locally (e.g. flip_radius) instead of calling
        neighbors() again -- the incoming list only depends on OTHER agents' radii (unaffected by
        our own r), so it does not need to be recomputed; only the two-way filter (distance <= our r,
        and the obstacles) does.
        """
        connected = [ (other, distance) for other, distance in incoming if distance <= r ]
        connected = self._through_obstacles(agent, r, connected)

        return connected

    # ---------------------------------------------------------------------------------------
    def _through_obstacles(self, agent: "Agent", r: float, pairs: List[Neighbor]) -> List[Neighbor]:
        """ Keep the links that survive the obstacles between `agent` (radius r) and the other end. """
        if self.channel is None or not len(self.obstacles): return pairs

        kept = []
        for other, distance in pairs:
            blocked    = self.channel.intersect  (agent.position, other.position, self.obstacles)
            attenuated = self.channel.attenuation(distance, r, other.r, blocked)

            if not attenuated: kept.append( (other, distance) )

        return kept

    # ---------------------------------------------------------------------------------------
    @staticmethod
    def _distance(agent: "Agent", other: "Agent") -> float:
        return np.linalg.norm(agent.position - other.position)

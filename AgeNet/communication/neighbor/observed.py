from typing import List

import omnet_bridge as bridge           # reads the snapshot of the last bridge.simulationStep()
from .base import BaseNeighborFinder, Neighbor

from typing import TYPE_CHECKING
if TYPE_CHECKING: from AgeNet.core import Agent


class ObservedNeighborFinder(BaseNeighborFinder):
    """
    Neighbors MEASURED by OMNeT++ instead of computed from geometry. The radio table of a vehicle
    (bridge.vehicle.getNeighbors) lists the senders whose beacon it received, so:

        incoming(i) = the table of i                              measured by i itself
        outgoing(i) = { j : i is in the table of j }              "who received ME": a broadcast has no
                                                                  acknowledgement, only the OTHER tables tell
        bidirectional(i) = incoming(i) AND outgoing(i)            (BaseNeighborFinder)

    Everything the bridge reports is considered current: a neighbor that is not heard any more is
    removed in C++ (AgeNetApp::updateNeighbors, NeighborTimeout). Keep
        cyclePeriod < NeighborTimeout < 2 * cyclePeriod
    or the effect of an action (e.g. a smaller radius) shows up late.

    `distance` is the one OMNeT++ measured at the RECEIVER (its own position now vs. the position
    inside the sender's beacon); for outgoing entries it is the one measured by that receiver.

    outgoing_neighbors() looks into the table of every other agent, so asking it for all agents costs
    O(N^2 * degree) per cycle: measured about 5 ms for 100 vehicles and 135 ms for 400. If that ever
    matters, build a "who heard whom" index once per observation.

    Senders that are not agents (e.g. a future traffic light) are skipped for now. Because such a
    sender never has a table of its own it could only ever appear in `incoming`, never in
    `bidirectional`: exactly the "one-way" relation. See the marked line in incoming_neighbors().
    """

    # ---------------------------------------------------------------------------------------
    def incoming_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        by_id = { other.id: other for other in all_agents }
        incoming = []

        for entry in bridge.vehicle.getNeighbors(agent.id):
            other = by_id.get(entry["vehicle_id"])
            if other is None or other is agent: continue        # <-- sender that is not an agent: ignored (extension point)

            incoming.append( (other, float(entry["distance"])) )

        return incoming

    # ---------------------------------------------------------------------------------------
    def outgoing_neighbors(self, agent: "Agent", all_agents: List["Agent"]) -> List[Neighbor]:
        outgoing = []

        for receiver in all_agents:
            if receiver is agent: continue

            for entry in bridge.vehicle.getNeighbors(receiver.id):
                if entry["vehicle_id"] == agent.id:
                    outgoing.append( (receiver, float(entry["distance"])) )
                    break                                       # a table lists every sender once

        return outgoing

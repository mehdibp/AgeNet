from AgeNet.environments import do_intersect


class ChannelModel:
    """
    What obstacles do to a link between two points. It belongs to the GEOMETRIC way of finding
    neighbors (GeometricNeighborFinder). When OMNeT++ is the world, the channel is simulated there
    (SimpleObstacleShadowing in config.xml) and this class is not used at all.
    """
    # ---------------------------------------------------------------------------------------
    def __init__(self, absorption: float):
        self.absorption = absorption

    # ---------------------------------------------------------------------------------------
    def intersect(self, position_a, position_b, obstacles) -> bool:
        """ Does the straight line between the two points cross an obstacle? """
        return do_intersect([position_a, position_b], obstacles)

    # ---------------------------------------------------------------------------------------
    def attenuation(self, distance: float, r_a: float, r_b: float, blocked: bool) -> bool:
        """
        True if the link is CUT. A link that does not cross an obstacle is never cut. One that does
        survives only if the distance is inside the radii of BOTH ends, reduced by the absorption.
        """
        crossing = (1.0 - self.absorption)

        if not blocked: return False
        if distance <= crossing * r_a and distance <= crossing * r_b: return False
        return True

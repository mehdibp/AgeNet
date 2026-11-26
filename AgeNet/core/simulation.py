import numpy as np
from typing import List

from .agent import Agent
from AgeNet.environments import Environment
from AgeNet.communication import BaseNeighborFinder


class AgentSimulator:
    # ----------------------------------------------------------------------------------
    def __init__(self, agent: Agent, neighbor_finder: BaseNeighborFinder, Functions: List[bool]=[True, True, True]):

        self.agent = agent
        self.neighbor_finder = neighbor_finder

        # Enable or disable different functions (different features) ------------------------
        self.moving, self.requesting, self.training = Functions


    # ----------------------------------------------------------------------------------
    def step(self, all_agents: List[Agent], steps_per_train: int=10):
        """ Executes ONE logical time step for the agent. """

        # 1. Physical environment change
        # call self.EnvChange(environment)

        # 2. Observe state
        self._update_neighbors(all_agents)
        state = self.agent.observe()
        hamiltonian_before = self.agent.energy
        state = [s+1 for s in state]

        # 3. RL action and apply it (radius change)
        action = self.agent.act(state)
        self.agent.apply_action(action)

        # 4. Observe next state
        self._update_neighbors(all_agents)
        self.agent.observe()
        hamiltonian_after = self.agent.energy

        # 5. Reward
        reward = -(hamiltonian_after - hamiltonian_before)

        # 6. Metropolis-like flip
        self.agent.flip_radius(-reward)
        next_state = self._resync_after_flip()
        next_state = [s+1 for s in next_state]

        # 7. Remember transition
        self.agent.remember(state, action, reward, next_state)

        # 8. request - learning
        if self.requesting: self.agent.decide_request()
        if self.training  : self.agent.learn(steps_per_train)


    # ----------------------------------------------------------------------------------
    def _update_neighbors(self, all_agents: List[Agent]):
        all_neighbors = self.neighbor_finder.neighbors(self.agent, all_agents)
        self.agent.update_neighbors(all_neighbors)

    # ----------------------------------------------------------------------------------
    def _resync_after_flip(self) -> np.ndarray:
        """
        Cheaply refresh k/neighbors/energy after flip_radius() changes agent.r, WITHOUT a full O(N)
        neighbor rescan: the finder only re-filters the incoming list that is already known.
        """
        agent = self.agent
        agent.bidirectional_neighbors = self.neighbor_finder.reconnect(agent, agent.incoming_neighbors, agent.r)
        return agent.observe()



class AgentsSimulator:
    # ----------------------------------------------------------------------------------
    def __init__(self, environment: Environment, agents: List[Agent], neighbor_finder: BaseNeighborFinder,
                 Functions: List[bool] = [True, True, True]):

        if not isinstance(neighbor_finder, BaseNeighborFinder):
            raise TypeError("AgentsSimulator(environment, agents, neighbor_finder, Functions): "
                            f"`neighbor_finder` must be a BaseNeighborFinder, got {type(neighbor_finder).__name__}")
        if not neighbor_finder.supports_what_if:
            raise TypeError(f"{type(neighbor_finder).__name__} cannot answer 'what if my radius were r?' (the effect of "
                            "a radius is only visible in the next observation), which AgentsSimulator needs. "
                            "Use SynchronousAgentsSimulator with it.")

        self.agents_simulator: List[AgentSimulator] = []
        self.environment = environment
        self.neighbor_finder = neighbor_finder

        for agent in agents: 
            self.add_agent(agent, Functions)


    # ----------------------------------------------------------------------------------
    def run(self, agents: List[Agent], steps_per_train: int=10):
        self.environment.step()
        
        order = list(self.agents_simulator)
        np.random.shuffle(order)
 
        for simulator in order:
            position, speed, direction, roadId = self.environment.get_entity(simulator.agent.id)
            simulator.agent.update_physical_state(position, speed, direction, roadId)
            simulator.step(agents, steps_per_train)

    # ----------------------------------------------------------------------------------
    def add_agent(self, agent: Agent, Functions: List[bool] = [True, True, True]):
        agent_simulator = AgentSimulator(agent, self.neighbor_finder, Functions)
        self.agents_simulator.append(agent_simulator)

    # ----------------------------------------------------------------------------------
    def remove_agent(self, agent: Agent):
        self.agents_simulator = [ sim for sim in self.agents_simulator if sim.agent is not agent ]



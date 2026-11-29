import numpy as np
from typing import Callable, List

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
        self._previous = None       # (state, action, hamiltonian) of its last decision (synchronous mode only)


    # ----------------------------------------------------------------------------------
    def step_immediate(self, all_agents: List[Agent], steps_per_train: int=10):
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
    def step_delayed(self, steps_per_train: int=10):
        """
        SYNCHRONOUS: decide on a neighbor snapshot that is already set (by AgentsSimulator). The effect of
        the new radius is not known yet, so the reward belongs to the PREVIOUS decision: what has
        happened since then. The Metropolis-like flip is applied one step late for the same reason.
        """
        agent = self.agent

        state       = agent.observe()
        hamiltonian = agent.energy
        state       = [s+1 for s in state]

        if self._previous is not None:
            previous_state, previous_action, previous_hamiltonian = self._previous

            reward = -(hamiltonian - previous_hamiltonian)
            agent.remember(previous_state, previous_action, reward, state)
            if self.training: agent.learn(steps_per_train)
            agent.flip_radius(-reward)

        action = agent.act(state)
        agent.apply_action(action)
        if self.requesting: agent.decide_request()

        self._previous = (state, action, hamiltonian)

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
                 Functions: List[bool]=[True, True, True], synchronous: bool=False, agent_factory: Callable| None=None):

        self.agents_simulator: List[AgentSimulator] = []
        self.environment     = environment
        self.neighbor_finder = neighbor_finder
        self.synchronous     = synchronous
        self.agent_factory   = agent_factory

        self._has_run_once = False          # synchronous: has the first snapshot been processed?

        for agent in agents: 
            self.add_agent(agent, Functions)


    # ----------------------------------------------------------------------------------
    def run(self, steps_per_train: int=10):
        """ One step of the world and of all agents. Returns False when the environment has finished. """

        if self.synchronous: return self._run_synchronous(steps_per_train)

        self.environment.step()
        if self.environment.finished: return
        self._follow_entities()

        agents = self.agents
        order  = list(self.agents_simulator)
        np.random.shuffle(order)

        for simulator in order:
            position, speed, direction, roadId = self.environment.get_entity(simulator.agent.id)
            simulator.agent.update_physical_state(position, speed, direction, roadId)
            simulator.step_immediate(agents, steps_per_train)

    # ----------------------------------------------------------------------------------
    def _run_synchronous(self, steps_per_train: int):
        # The first call decides on the world as it is (environment.start() of OMNeT++ has already received
        # its first observation); from then on every call first advances the world.
        if self._has_run_once:
            self.environment.step()
            if self.environment.finished: return

        self._has_run_once = True

        self._follow_entities()
        agents = self.agents

        # Phase 1: everybody takes over the SAME snapshot.
        for agent in agents:
            agent.update_physical_state( *self.environment.get_entity(agent.id) )
        for agent in agents:
            agent.update_neighbors( self.neighbor_finder.neighbors(agent, agents) )

        # Phase 2: everybody decides. The new radii are in agent.r; with OMNeT++ the main loop hands them over
        for simulator in self.agents_simulator:
            simulator.step_delayed(steps_per_train)

    # ----------------------------------------------------------------------------------
    def _follow_entities(self):
        """ With an agent_factory: one agent per entity of the environment (by id). """
        if self.agent_factory is None: return

        ids     = self.environment.get_entity_ids()
        present = set(ids)

        # remove -------------------
        simulators_to_remove: List[AgentSimulator] = []
        for sim in self.agents_simulator:
            if sim.agent.id not in present:
                simulators_to_remove.append(sim)
        for simulator in simulators_to_remove:
            self.remove_agent(simulator.agent)

        # add ----------------------
        known = { sim.agent.id for sim in self.agents_simulator }
        for entity_id in ids:
            if entity_id not in known:
                entity = self.environment.get_entity(entity_id)
                agent = self.agent_factory(entity_id, entity)
                self.add_agent(agent)

    # ----------------------------------------------------------------------------------
    def add_agent(self, agent: Agent, Functions: List[bool] = [True, True, True]):
        agent_simulator = AgentSimulator(agent, self.neighbor_finder, Functions)
        self.agents_simulator.append(agent_simulator)

    # ----------------------------------------------------------------------------------
    def remove_agent(self, agent: Agent):
        self.agents_simulator = [ sim for sim in self.agents_simulator if sim.agent is not agent ]


    # ----------------------------------------------------------------------------------
    @property
    def agents(self) -> List[Agent]:
        return [ sim.agent for sim in self.agents_simulator ]

    @property
    def finished(self) -> bool:
        return self.environment.finished

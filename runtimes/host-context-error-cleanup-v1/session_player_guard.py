"""Active graph policy. Explicitly NOT full UObject/ReconnectGuard-v2 equivalence.

Reuse unchanged active identity/possession checks, but never label disappearance
from the session graph as proven full unpossession or destruction. Reappearance of
an observed disconnected controller address is rejected, including address reuse.
"""
from player_guard import PlayerGuard, nonzero


class SessionPlayerGuard:
    def __init__(self, host_id, client_id):
        self.active = PlayerGuard(host_id, client_id)
        self.client_id = client_id
        self.remote = None
        self.detached = set()
        self.failure = None

    def observe(self, sample):
        report = {'schema': 'host-session-classification-v1', 'pass': False,
                  'inventory_scope': 'active_session_graph_v1',
                  'complete_global_inventory': False, 'full_retirement_proven': False}
        def need(condition, reason):
            if not condition:
                raise ValueError(reason)
        try:
            need(self.failure is None, 'latched_failure:' + str(self.failure))
            need(sample.get('inventory_scope') == 'active_session_graph_v1', 'missing_or_wrong_inventory_scope')
            players = sample['players']; connections = sample['graph_connections']
            need(isinstance(connections, dict) and len(connections) == sample['client_connections'], 'incomplete_connection_graph')
            own = sample['own']['controller']
            measurement = sample['measurement']
            need('measurement_error' not in sample and measurement['input_outer'] == own == measurement['input_component_owner'] and nonzero(measurement['input_component']), 'input_ownership_or_measurement_failure')
            need(type(measurement['move_ignored']) is bool and type(measurement['look_ignored']) is bool, 'missing_input_state')
            remote = [p for p in players if p['controller'] != own]
            need(len(remote) == len(connections), 'controller_connection_cardinality')
            need(len(remote) <= 1, 'extra_remote_connections')
            observed = None
            if remote:
                p = remote[0]
                connection = connections.get('1')
                need(isinstance(connection, dict), 'missing_connection_record')
                need(connection.get('children') == 0 and type(connection['children']) is int, 'extra_or_unknown_child_connections')
                need(nonzero(connection['connection']) and p.get('connection') == p['player'] == connection['connection'], 'connection_player_mismatch')
                need(p['controller'] == connection['controller'], 'connection_controller_mismatch')
                need(connection.get('native_peer') == self.client_id == p.get('steam_id'), 'unauthenticated_or_unexpected_peer')
                observed = p['controller']
                need(observed not in self.detached, 'detached_controller_reentered_active_graph')
                need(self.remote is None or self.remote == observed, 'remote_replaced_without_observed_disconnect')
            # No inactive objects are invented or passed to the old full-inventory
            # retirement branch. That branch's stronger claims remain historical.
            legacy = self.active.observe(sample)
            need(legacy['pass'], 'active_checks:' + legacy.get('reason', 'failed'))
            if self.remote and observed is None:
                self.detached.add(self.remote)
                need(len(self.detached) <= 128, 'bounded_lifecycle_history_exhausted')
            self.remote = observed
            report.update({'pass': True, 'source_sequence': sample['sequence'],
                           'graph_controllers': legacy['raw_controllers'],
                           'active_controllers': legacy['active_controllers'],
                           'detached_unobserved_controllers': sorted(self.detached),
                           'client_connections': sample['client_connections']})
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            self.failure = str(exc); report['reason'] = self.failure
        return report

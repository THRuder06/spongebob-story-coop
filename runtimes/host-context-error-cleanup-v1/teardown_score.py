"""Owned-resource observation gate. Never fills the full oracle's unknown cleanup."""
import json
from pathlib import Path
def evaluate(run,role):
    run=Path(run);checks={};summary={}
    try:
        if role=='host':
            rows=[json.loads(x)for x in (run/'host-metadata-lifetime.jsonl').read_text().splitlines()]
            last=rows[-1]
            checks['real_callback_registered']=any(x['event']=='registered' and x['registered_abi_flag'] for x in rows)
            checks['real_callback_received']=last['delivered']>=1 and last['accepted']>=1
            checks['exact_registration_lifetime']=last['register_calls']==last['unregister_calls']==1
            checks['own_callback_unregistered']=not last['registered_bookkeeping'] and not last['registered_abi_flag'] and not last['listening'] and last['in_flight']==0
            checks['no_io_failure']=not(run/'host-metadata-lifetime-io-error.txt').exists()
            summary={'mod_callback_registered':last['registered_abi_flag'],'in_flight':last['in_flight'],'rejected_actual_deliveries':last['rejected']}
        else:
            rows=[json.loads(x)for x in (run/'client-teardown.jsonl').read_text().splitlines()];last=rows[-1]
            checks['armed_observation']=any(x['event']=='armed' and x['slot_states']==[2]*8 for x in rows)
            checks['slots_never_unknown']=all(0 not in x['slot_states'] for x in rows)
            checks['observed_cancel']=last['event'] in ('cancel_restored','cancel_draining')
            checks['correct_final_hook_states']=last['slot_states']==([2,2,1,1,1,1,1,1] if last['released'] else [1]*8)
            checks['no_active_wrapper_at_final_snapshot']=last['in_flight']==[0]*8 and last['entered']==last['returned']
            checks['no_owned_menu_registration']=not last['owned_menu_registration']
            checks['delegate_accounting']=last['join_delegate_forwarded']+last['join_delegate_denied']==last['entered'][1]
            checks['no_io_failure']=not(run/'client-teardown-io-error.txt').exists()
            summary={'released':last['released'],'slot_states':last['slot_states'],'actual_late_success_denied':last['actual_late_success_denied'],
                     'result_hooks_draining':last['released'],'in_flight':last['in_flight']}
        checks['unknown_native_cleanup_preserved']=all(x['engine_pending_tasks'] is None and x['session_removed'] is None for x in rows)
    except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
        checks['complete_observation']=False;summary['error']=str(exc)
    return {'scope':'MOD_OWNED_LIFETIMES_NOT_FULL_NATIVE_TEARDOWN','pass':bool(checks) and all(checks.values()),'checks':checks,'observed':summary,
            'complete_native_cleanup_proven':False,'late_result_runtime_tested':summary.get('actual_late_success_denied',0)>0}

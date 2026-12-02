"""Verify one explicit R01 research report and benchmark loaded exact queries."""
import argparse
import json
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns
from threadrom.engineering_response_history import HistoryPin, ResponseKey, load_nodal_history

PIN=HistoryPin(
    report_sha256='0522829641c295c64d6bf00d9229802cb1792776911ad0eb9a8753b41790412f',
    case_hash='1dccd5e45a2e0af23f5b7e9a9830bdcbc778b68b26513d6377f2c8c010c0fb6c',
    run_id='trm_fem_ea59afc5f6c8_cal_02',
    certificate_sha256='d0fe38ee2658c524ddd75b5bc336fa26e25e55d789ea515e99528f32fc902930',
    extractor_sha256='fc2552da5b2d0a15307f2fcfe78a208206931f85a6f2e1799b9b2ae8d45bbcff',
    inventory_sha256='6dc4e00ddf1e485d14c4cce6ed681bf41064db36dfca0695b3e879e8a6dc0686',
    input_deck_sha256='8f63d22d7d4d34cf0d04f887d4f2ee48e0563fa7060e196374a33bfcc4ec039b',
    frd_sha256='ba9310c80ba24e7506927668fd7797bf606aec5bb11b9bf2131c1d2682ad5546',
    sta_sha256='36a3a4f5d8205c1edfd2c8d0918e73015068b525c3d295e10ce79024e0625283',
)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--report',type=Path,required=True);a=ap.parse_args()
    t=perf_counter_ns();h=load_nodal_history(a.report,PIN);load_ms=(perf_counter_ns()-t)/1e6
    if len(h.keys)!=192 or len(h.checkpoints)!=20 or h.checkpoints[-1][2]!=1.0:raise ValueError('Unexpected R01 response scope')
    peaks={'BOLT':859.0032598372371,'HEAD_SIDE_MEMBER':289.3880174190514,'NUT':1705.2899555877498,'NUT_SIDE_MEMBER':137.22955311644898}
    summary={}
    for region,expected in peaks.items():
        s={stat:h.query(ResponseKey(region,'von_mises_stress_mpa',stat)).values[-1] for stat in ('min','mean','p95','max')}
        if abs(s['max']-expected)>1e-8:raise ValueError('Final summary mismatch: '+region)
        s['peak_to_p95_ratio']=s['max']/s['p95'] if s['p95']>0 else None
        summary[region]=s
    keys=h.keys
    def query_all():return tuple(h.query(k).values[-1] for k in keys)
    expected=query_all();times=[]
    for _ in range(100):
        t=perf_counter_ns();result=query_all();times.append((perf_counter_ns()-t)/1e6)
        if result!=expected:raise ValueError('Query drift')
    print('RECEIPT_JSON:',json.dumps({'status':'PINNED_EXACT_RESPONSE_HISTORY_QUERY_VERIFIED_RESEARCH_ONLY','report_sha256':PIN.report_sha256,'response_series':len(keys),'increments':len(h.checkpoints),'scalar_values':len(keys)*len(h.checkpoints),'final_von_mises_nodal_mpa':summary,'verified_report_load_ms':load_ms,'warm_query_count':len(times),'warm_bundle_median_ms':median(times),'warm_bundle_p95_ms':quantiles(times,n=100,method='inclusive')[94],'warm_bundle_max_ms':max(times),'timing_scope':'loaded exact final-value retrieval of 192 statistics, excludes report loading, ROM, full gateway and rendering','raw_artifacts_reverified':False,'formal_numerical_qualification':False,'training_authorized':False,'production_use_authorized':False},sort_keys=True,allow_nan=False))

if __name__=='__main__':main()

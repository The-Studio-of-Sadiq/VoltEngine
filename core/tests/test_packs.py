from __future__ import annotations
import json
import tempfile
from pathlib import Path
import pytest
from voltengine.packs import compute_pack_sha256, load_pack
from voltengine.packs.cli import validate_pack
from voltengine.cgm.models import Line, Transformer2W

REPO = Path(__file__).resolve().parents[2]
PACKS = REPO / 'standards' / 'packs'

@pytest.mark.parametrize('name',['pack-iec-global','pack-ansi-us','pack-bd-bnbc'])
def test_all_packs_validate(name):
    validate_pack(PACKS/name)

def test_bd_inherits_catalog_and_overrides_currency():
    bd=load_pack('pack-bd-bnbc',REPO/'standards')
    iec=load_pack('pack-iec-global',REPO/'standards')
    assert len(bd.catalog)==len(iec.catalog)
    assert bd.grid_defaults['default_currency']=='BDT'
    assert 'BDT' in bd.rates
    assert bd.locales['bn']

def test_cycle_detection():
    tmp_path = Path(tempfile.mkdtemp(prefix="volt-pack-cycle-"))
    packs=tmp_path/'packs'; packs.mkdir()
    for pid,parent in [('a','b'),('b','a')]:
        p=packs/pid;p.mkdir()
        (p/'pack.volt.json').write_text(json.dumps({'id':pid,'name':pid,'version':'1.0.0','extends':parent,'license':'MIT','engine_compat':'*','grid_defaults':{},'entry_points':{'rules':'rules.yaml','catalog':[],'rates':{},'templates':{},'locales':{}}}))
        (p/'rules.yaml').write_text('schema_version: "1.0"\npack_id: "'+pid+'"\n')
    with pytest.raises(ValueError,match='cycle'):
        load_pack('a',tmp_path)

def test_hash_stable():
    p=PACKS/'pack-iec-global'
    assert compute_pack_sha256(p)==compute_pack_sha256(p)

def test_catalog_line_and_transformers_map_to_cgm():
    pack=load_pack('pack-iec-global',REPO/'standards')
    cables=[r for r in pack.catalog.values() if r.get('type')=='cable']
    transformers=[r for r in pack.catalog.values() if r.get('type')=='transformer']
    for i,r in enumerate(cables):
        Line(id=f'line-{i}',from_bus='a',to_bus='b',length_km=1,r_ohm_per_km=r['r_ohm_per_km'],x_ohm_per_km=r['x_ohm_per_km'],c_nf_per_km=r['c_nf_per_km'],max_i_ka=r['max_i_ka'],r0_ohm_per_km=r.get('r0_ohm_per_km'),x0_ohm_per_km=r.get('x0_ohm_per_km'))
    for i,r in enumerate(transformers):
        Transformer2W(id=f'tx-{i}',hv_bus='a',lv_bus='b',sn_mva=r['sn_mva'],vn_hv_kv=r['vn_hv_kv'],vn_lv_kv=r['vn_lv_kv'],vk_percent=r['vk_percent'],vkr_percent=r['vkr_percent'],pfe_kw=r['pfe_kw'],i0_percent=r['i0_percent'],vector_group=r['vector_group'],shift_degree=r.get('shift_degree',330))

@pytest.mark.parametrize('name',['pack-iec-global','pack-ansi-us'])
def test_cable_ampacity_is_not_a_short_circuit_rating(name):
    """max_i_ka feeds cable sizing: continuous ampacity, never the 1 s withstand (~95-143 A/mm2)."""
    cables=[r for r in load_pack(name,REPO/'standards').catalog.values() if r.get('type')=='cable' and r.get('size_mm2')]
    assert cables
    for r in cables:
        assert r['max_i_ka']*1000/r['size_mm2']<20, r['id']

def test_catalog_text_has_no_lost_characters():
    for path in PACKS.glob('*/catalog/*.json'):
        text=path.read_text(encoding='utf-8-sig')
        assert not any(bad in text for bad in ('mm?','?C','\ufffd','\u00c2','\u00e2\u20ac')), path

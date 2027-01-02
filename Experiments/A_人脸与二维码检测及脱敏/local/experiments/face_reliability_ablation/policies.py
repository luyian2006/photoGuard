"""Single predeclared diagnostic relaxations; not a production recommendation."""
PROTOCOL={
 'type':'post-test diagnostic; final reliability gate only, identical A0-generated candidate pool',
 'A0':'Production reliable_face predicate; original cached result is the reference',
 'A1':'Accept all final pre-filter groups; retain all other A0 candidate generation/merging/rescue behavior',
 'A2':{'production_small_branch':'max(predicted bbox side)<=48',
       'small':'A>=.80 OR B>=.70 OR (A>=.65 AND B>=.45) OR (scaled_A>=.65 AND >=2 scales with A>=.60)',
       'other':'A>=.75 OR B>=.50 OR (A>=.60 AND B>=.40)',
       'include_A0':True},
 'A3':'A0 OR (A2 AND predicted bbox area<32^2). No ground truth is used for filtering.',
 'fixed_candidate_rule':'Do not patch reliable_face globally: it also controls gamma view generation and rescue. All groups reuse the actual A0 pre-final-filter pool.',
 'size_metrics':'GT bbox area<32^2 small; 32^2<=area<96^2 medium; >=96^2 large',
 'not_tuned':'One A2/A3 rule fixed before supplemental traces; no threshold search; no production edits',
 'iou':.5,'mask_expand':4,
}

def accept(region,group,production):
    a0=production(region)
    if group=='A0':return a0
    if group=='A1':return True
    if a0:return True
    box=region['bbox'];w,h=box[2]-box[0],box[3]-box[1]
    if group=='A3' and w*h>=1024:return False
    sources=region.get('detector_sources',[])
    a=max((s['score'] for s in sources if s['source']=='A'),default=0.)
    b=max((s['score'] for s in sources if s['source']=='B'),default=0.)
    if max(w,h)<=48:
        scaled=max((s['score'] for s in sources if s['source']=='A' and s.get('scale',1)>1),default=0.)
        scales={s['scale'] for s in sources if s['source']=='A' and s.get('scale',1)>1 and s['score']>=.60}
        return a>=.80 or b>=.70 or (a>=.65 and b>=.45) or (scaled>=.65 and len(scales)>=2)
    return a>=.75 or b>=.50 or (a>=.60 and b>=.40)

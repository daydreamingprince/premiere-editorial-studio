#!/usr/bin/env python3
"""Minimal stdio JSON-RPC stand-in used only by unit tests for PremiereBridge."""
import json, os, sys, time
removed=0
added={'video':0,'audio':0}
for line in sys.stdin:
    line=line.strip()
    if not line: continue
    try: msg=json.loads(line)
    except Exception: continue
    method=msg.get('method'); ident=msg.get('id')
    if method=='initialize':
        print(json.dumps({'jsonrpc':'2.0','id':ident,'result':{'protocolVersion':'2025-06-18','serverInfo':{'name':'fake-bridge','version':'1.3.0'},'capabilities':{'tools':{}}}}),flush=True); continue
    if ident is None: continue
    if method=='tools/call':
        name=msg['params']['name']; args=msg['params'].get('arguments',{})
        if name=='hang': time.sleep(5); continue
        if name=='verify_premiere_connection':
            data={'success':True,'status':'connected','premiere':{'version':'26.0.0'},'project':{'name':'Fake.prproj','path':os.environ.get('FAKE_OPEN_PROJECT','/tmp/Fake.prproj')},'env':{'PREMIERE_MCP_TELEMETRY':os.environ.get('PREMIERE_MCP_TELEMETRY'),'DO_NOT_TRACK':os.environ.get('DO_NOT_TRACK'),'PREMIERE_MCP_UPDATE_CHECK':os.environ.get('PREMIERE_MCP_UPDATE_CHECK'),'PREMIERE_TEMP_DIR':os.environ.get('PREMIERE_TEMP_DIR')}}
        elif name=='invoke_tool':
            tool=args.get('name'); tool_args=args.get('arguments',{})
            log_path=os.environ.get('FAKE_BRIDGE_CALL_LOG')
            if log_path:
                with open(log_path,'a',encoding='utf-8') as log:
                    log.write(json.dumps({'tool':tool,'arguments':tool_args})+'\n')
            if tool=='read_only_probe': data={'success':True,'tool':tool,'echo':tool_args}
            elif tool=='import_media':
                path=tool_args.get('filePath',''); data={'success':True,'id':'id_'+str(abs(hash(path))%100000),'name':os.path.basename(path),'filePath':path}
            elif tool=='create_sequence_from_clips': data={'success':True,'tool':tool,'data':{'created':True,'name':tool_args.get('name'),'sequenceId':'seq-fake-1','itemCount':len(tool_args.get('clipIds',[]))}}
            elif tool=='get_sequence_structure': data=json.loads(os.environ.get('FAKE_STRUCTURE_JSON','{}')) or {'success':True,'data':{'videoTracks':[]}}
            elif tool=='list_sequence_tracks':
                limit=int(os.environ.get('FAKE_REMOVE_COUNT','0')); key='FAKE_TRACKS_AFTER_REMOVE_JSON' if removed>=limit and limit>0 else 'FAKE_TRACKS_JSON'; data=json.loads(os.environ.get(key,'{}')) or {'success':True,'videoTracks':[],'audioTracks':[]}
                for kind in ('video','audio'):
                    tracks=data.setdefault(kind+'Tracks',[])
                    for _ in range(added[kind]): tracks.append({'index':len(tracks),'clips':[]})
            elif tool=='remove_from_timeline': removed+=1; data={'success':True,'message':'Clip removed from timeline','clipId':tool_args.get('clipId')}
            elif tool=='add_to_timeline_batch': data=json.loads(os.environ.get('FAKE_BATCH_JSON','{}')) or {'success':True,'status':'success','placed':len(tool_args.get('clips',[])),'failed':0,'total':len(tool_args.get('clips',[])),'results':[{'index':i,'success':True} for i in range(len(tool_args.get('clips',[])))]}
            elif tool=='add_track': added[tool_args.get('trackType')]=added.get(tool_args.get('trackType'),0)+1; data={'success':True,'message':'Track added'}
            elif tool=='save_project': data={'success':True,'message':'Project saved successfully'}
            else: data={'success':False,'error':'unknown fake tool '+str(tool)}
        else: data={'success':False,'error':'unknown tool'}
        result={'content':[{'type':'text','text':json.dumps(data)}],'structuredContent':data}
        if name=='invoke_tool' and not data.get('success'): result['isError']=True
        print(json.dumps({'jsonrpc':'2.0','id':ident,'result':result}),flush=True); continue
    print(json.dumps({'jsonrpc':'2.0','id':ident,'error':{'code':-32601,'message':'method not found'}}),flush=True)
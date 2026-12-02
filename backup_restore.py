import json
import hashlib
import streamlit as st

TABLES = ('inventory','orders_v21','sales','customers_v21','purchase_orders_v21','supplier_mapping_v21','green_coffee_v21','coffee_catalog_v2','roast_batches_v2','activity_v21','sale_archive_rc1','bundle_templates_v21')

def validate(data):
    if not isinstance(data,dict) or data.get('format')!='NawatCORE-full-v1' or set(data.get('tables',{}))!=set(TABLES):
        raise ValueError('Not a compatible full NawatCORE backup.')
    for name,rows in data['tables'].items():
        if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):
            raise ValueError('Invalid rows: '+name)

def render(db):
    st.header('Backup & Restore')
    st.caption('Full JSON snapshots include business records, not credentials. Keep downloads private.')
    if st.button('Prepare full backup'):
        try:
            data=db.rpc('backup_full_final').execute().data
            validate(data)
            st.session_state['full_backup']=json.dumps(data,ensure_ascii=False,indent=2)
        except Exception as e: st.error(str(e))
    if 'full_backup' in st.session_state:
        st.download_button('Download full JSON backup',st.session_state['full_backup'],'NawatCORE_full_backup.json','application/json')
    st.divider()
    st.subheader('Import / Restore')
    st.warning('Restore replaces all listed business tables. Merge inserts only new records; conflicting records cause the entire import to fail.')
    upload=st.file_uploader('Full JSON backup',type=['json'])
    if not upload: return
    try:
        raw=upload.getvalue(); data=json.loads(raw); validate(data)
    except Exception as e: st.error(str(e)); return
    digest=hashlib.sha256(raw).hexdigest()
    st.dataframe([{'Table':k,'Records':len(v)} for k,v in data['tables'].items()],hide_index=True)
    mode=st.radio('Import mode',['Merge','Restore (replace all)'])
    if st.button('Prepare safety backup and validate'):
        try:
            current=db.rpc('backup_full_final').execute().data; validate(current)
            st.session_state['restore_safety']=(digest,mode,json.dumps(current,ensure_ascii=False,indent=2))
        except Exception as e: st.error(str(e))
    safety=st.session_state.get('restore_safety')
    if not safety or safety[:2]!=(digest,mode): return
    st.download_button('Download current database safety backup',safety[2],'NawatCORE_before_import.json','application/json')
    saved=st.checkbox('I saved the safety backup and understand the selected import mode.',key='saved_'+digest+mode)
    confirm=st.text_input('Type IMPORT to confirm',key='confirm_'+digest+mode)
    if st.button('Execute import',disabled=not saved or confirm!='IMPORT'):
        try:
            db.rpc('restore_full_final',{'p_data':data,'p_replace':mode.startswith('Restore'),'p_expected':json.loads(safety[2])}).execute()
            st.session_state.pop('restore_safety',None); st.session_state.pop('full_backup',None)
            st.cache_data.clear(); st.success('Import completed. Reload other open app sessions.')
        except Exception as e: st.error('Import failed; database transaction rolled back: '+str(e))

import clean from '../../skills/dm-sticker-layout/scripts/clean_stickers.py?raw';
import nest from '../../skills/dm-sticker-layout/scripts/nest.py?raw';
import compose from '../../skills/dm-sticker-layout/scripts/compose.py?raw';
import pipeline from './pipeline.py?raw';
import colorProfile from '../../skills/dm-sticker-layout/scripts/color_profile.py?raw';
const base = new URL('/runtime/v0.27.7/', self.location.origin).href;
let runtime;
const progress = message => self.postMessage({type:'progress',message});
async function init(){
  if(runtime) return runtime;
  progress('Loading the local Python engine (first use only)');
  const {loadPyodide} = await import(/* @vite-ignore */ base+'pyodide.mjs');
  const py = await loadPyodide({indexURL:base});
  progress('Loading image processing libraries');
  await py.loadPackage(['numpy','scipy','pillow']);
  for(const [name,source] of Object.entries({clean_stickers:clean,nest,compose,pipeline,color_profile:colorProfile})) py.FS.writeFile('/'+name+'.py',source);
  await py.runPythonAsync("import sys; sys.path.insert(0, '/'); import pipeline");
  runtime = py;
  return py;
}
self.onmessage = async ({data})=>{
  try{
    const py = await init();
    const root='/jobs/'+crypto.randomUUID();
    py.FS.mkdirTree(root+'/input');
    try{
      for(const f of data.files) py.FS.writeFile(root+'/input/'+f.safeName,new Uint8Array(f.bytes));
      py.globals.set('job_root',root);
      py.globals.set('job_options',JSON.stringify(data.options));
      py.globals.set('job_progress',progress);
      const raw = await py.runPythonAsync('import json; json.dumps(pipeline.run(job_root, json.loads(job_options), job_progress))');
      const result = JSON.parse(raw);
      const read = path => py.FS.readFile(root+'/'+path);
      result.sheets = result.sheets.map(s=>({...s,preview:read(s.preview),composite:read(s.composite),layers:s.layers.map(path=>({name:path.split('/').pop(),bytes:read(path)}))}));
      result.cleaned = result.cleaned.map(f=>({...f,bytes:read(f.path)}));
      result.zip = read('dm-stickers.zip');
      self.postMessage({type:'result',result});
    }finally{
      py.runPython("import shutil; shutil.rmtree(job_root, ignore_errors=True)");
    }
  }catch(error){self.postMessage({type:'error',message:String(error.message||error).trim().split('\n').at(-1).replace(/^(ValueError|OSError|ImportError|UnidentifiedImageError): /,'')});}
};

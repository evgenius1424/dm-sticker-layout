import {mkdir,readFile,rename,writeFile,stat} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const exec=promisify(execFile);
const version='0.27.7';
const base='https://cdn.jsdelivr.net/pyodide/v'+version+'/full/';
const target=fileURLToPath(new URL('./public/runtime/v'+version+'/',import.meta.url));
await mkdir(target,{recursive:true});
async function get(name,sha){
  const destination=path.join(target,name);
  async function valid(file){
    try{
      if(!(await stat(file)).size)return false;
      return !sha||createHash('sha256').update(await readFile(file)).digest('hex')===sha;
    }catch{return false}
  }
  if(await valid(destination))return;
  const temporary=destination+'.part';
  await exec('curl',['--fail','--silent','--show-error','--location','--retry','2','--max-time','180',base+name,'-o',temporary]);
  if(!await valid(temporary))throw new Error('Invalid runtime asset: '+name);
  await rename(temporary,destination);
}
await get('pyodide-lock.json');
const lock=JSON.parse(await readFile(path.join(target,'pyodide-lock.json'),'utf8'));
const packages=new Set();
function add(name){if(packages.has(name))return;packages.add(name);for(const dep of lock.packages[name].depends)add(dep)}
for(const name of ['numpy','scipy','pillow'])add(name);
await Promise.all([
 ...['pyodide.mjs','pyodide.asm.js','pyodide.asm.wasm','python_stdlib.zip'].map(name=>get(name)),
 ...[...packages].map(name=>get(lock.packages[name].file_name,lock.packages[name].sha256))
]);
console.log('Pinned Pyodide '+version+' runtime ready ('+packages.size+' packages).');

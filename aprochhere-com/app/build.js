const fs = require('fs');
const path = require('path');
function copyDir(src,dst){
  if(!fs.existsSync(src)) return;
  fs.mkdirSync(dst,{recursive:true});
  for(const e of fs.readdirSync(src,{withFileTypes:true})){
    const s=path.join(src,e.name); const d=path.join(dst,e.name);
    if(e.isDirectory()) copyDir(s,d); else fs.copyFileSync(s,d);
  }
}
const dist=path.join(__dirname,'dist');
fs.rmSync(dist,{recursive:true,force:true});
fs.mkdirSync(dist,{recursive:true});
copyDir(path.join(__dirname,'public'), dist);
// ensure styles/js from src are present
copyDir(path.join(__dirname,'src/styles'), path.join(dist,'styles'));
copyDir(path.join(__dirname,'src/js'), path.join(dist,'js'));
function copyPages(dir, out){
  fs.mkdirSync(out,{recursive:true});
  for(const e of fs.readdirSync(dir,{withFileTypes:true})){
    const s=path.join(dir,e.name); const d=path.join(out,e.name);
    if(e.isDirectory()) copyPages(s,d);
    else if(e.name.endsWith('.html')) fs.copyFileSync(s,d);
  }
}
copyPages(path.join(__dirname,'src/pages'), dist);
console.log('built');

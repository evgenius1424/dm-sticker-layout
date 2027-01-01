import {readFile,writeFile,rm} from 'node:fs/promises';
const {html} = await import('../.ssr/prerender.js');
const path = new URL('../dist/index.html',import.meta.url);
let document=await readFile(path,'utf8');
if (!document.includes('<div id="root"></div>')) throw new Error('Missing prerender root');
document=document.replace('<div id="root"></div>', '<div id="root">'+html+'</div>');
const hostname=process.env.SITE_URL||process.env.VERCEL_PROJECT_PRODUCTION_URL;
if(hostname){
  const u=new URL(hostname.startsWith('http')?hostname:'https://'+hostname);
  if(u.protocol!=='https:'||!/^https:\/\/[a-z0-9.-]+$/.test(u.origin))throw new Error('Invalid production URL');
  const canonical=u.origin+'/';
  document=document.replace('</head>','<link rel="canonical" href="'+canonical+'"><meta property="og:url" content="'+canonical+'"></head>');
  await writeFile(new URL('../dist/sitemap.xml',import.meta.url),'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>'+canonical+'</loc></url></urlset>');
  await writeFile(new URL('../dist/robots.txt',import.meta.url),'User-agent: *\nAllow: /\nSitemap: '+u.origin+'/sitemap.xml\n');
}
await writeFile(path,document);
await rm(new URL('../.ssr',import.meta.url),{recursive:true,force:true});

export const base = 'https://gallary.roleplay-chat.com';
export const pageSize = 30;
const siteName = 'K-POP Stars: WHAT IF?';
const homeTitle = siteName+' | AI Fan Art & Photo Gallery';
const homeDescription = 'Explore K-pop AI fan art by idol, group or concept. Browse fictional portraits of K-pop stars as knights, doctors, wizards and more, and download your favorites.';
const publisher = {'@type':'Organization', name:'Roleplay-chat.com', url:'https://roleplay-chat.com/', sameAs:['https://www.youtube.com/@KpopStarsWhatIf']};
const escape = s => String(s).replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'}[c]));
const scriptJSON = data => JSON.stringify(data).replace(/</g,'\\u003c');
const pagePath = n => n===1 ? '/' : '/page/'+n+'/';
const photoPath = id => '/image/'+encodeURIComponent(id);
const subject = row => `${row.idol} (${row.group_name})`;
const caption = row => `${subject(row)} · ${row.concept} · Concept ${row.position} of 3`;

export function publicRow(row){
 const path='/media/'+encodeURIComponent(row.id);
 return {...row,tags:JSON.parse(row.tags),image:path,thumbnail:path+'?thumb=1',download:path+'?download=1',
  alt:`${subject(row)}, ${row.concept} concept — AI fan art ${row.position} of 3`};
}

function metadata(detail,items,page){
 const first=detail||items[0];
 const title=detail ? `${subject(detail)} · ${detail.concept} AI fan art (${detail.position}/3) | ${siteName}`
   : homeTitle+(page===1?'':' – Page '+page);
 const description=detail
   ? `View ${subject(detail)} in this ${detail.concept} concept, portrait ${detail.position} of 3. Download the fictional K-pop AI fan art. This is not an official photograph.`
   : page===1 ? homeDescription : `Browse page ${page} of the K-pop AI fan art gallery, featuring ${subject(first)} and more. Explore the concepts and download individual portraits.`;
 const url=base+(detail ? photoPath(detail.id) : pagePath(page));
 const image=base+(first?.image||'/favicon-180.png');
 const alt=first?.alt||'Roleplay Chat gallery logo';
 const site={'@type':'WebSite','@id':base+'/#website',name:siteName,url:base+'/',description:homeDescription,inLanguage:'en',publisher};
 const schema=detail ? {
  '@context':'https://schema.org','@type':'ImageObject',name:title,description,url,contentUrl:image,
  encodingFormat:'image/webp',thumbnailUrl:base+detail.thumbnail,caption:alt,representativeOfPage:true,
  creator:publisher,creditText:'Roleplay-chat.com · AI-generated fictional fan art',
  datePublished:new Date(detail.created_at).toISOString(),mainEntityOfPage:{'@type':'WebPage','@id':url,name:title,isPartOf:site}
 } : {
  '@context':'https://schema.org','@type':'CollectionPage',name:title,description,url,inLanguage:'en',isPartOf:site,
  mainEntity:{'@type':'ItemList',itemListElement:items.map((item,i)=>({
    '@type':'ListItem',position:i+1,name:caption(item),url:base+photoPath(item.id)
  }))}
 };
 const og={'og:type':'website','og:site_name':siteName,'og:locale':'en_US','og:title':title,'og:description':description,
  'og:url':url,'og:image':image,'og:image:type':first?'image/webp':'image/png','og:image:alt':alt};
 const meta={description,robots:'index,follow,max-image-preview:large','twitter:card':'summary_large_image',
  'twitter:title':title,'twitter:description':description,'twitter:image':image,'twitter:image:alt':alt};
 const tags=(attributes,key)=>Object.entries(attributes).map(([k,v])=>`<meta ${key}="${k}" content="${escape(v)}">`).join('\n');
 return `<title>${escape(title)}</title>
<link rel="canonical" href="${escape(url)}">
${tags(meta,'name')}
${tags(og,'property')}
<script type="application/ld+json">${scriptJSON(schema)}</script>`;
}

function tileMarkup(item,index){
 return `<article class="tile"><div class="tile-photo"><a class="open-photo" href="${photoPath(item.id)}"><img width="270" height="480" loading="${index<2?'eager':'lazy'}" src="${escape(item.thumbnail)}" alt="${escape(item.alt)}"></a></div><span class="tile-caption">${escape(item.idol+' · '+item.concept)}</span></article>`;
}

function detailMarkup(item){
 if(!item)return '';
 return `<section class="seo-detail"><h1>${escape(caption(item))}</h1>
<img class="detail-photo" width="1080" height="1920" fetchpriority="high" src="${escape(item.image)}" alt="${escape(item.alt)}">
<p class="disclaimer">Fictional AI fan art. Not an official photograph or endorsement.</p>
<p class="detail-links"><a href="${escape(item.download)}" download>Download photo</a><a href="/">Browse more K-pop fan art</a></p></section>`;
}

function pageLinks(page,hasMore){
 if(page===1&&!hasMore)return '';
 const prev=page>1 ? `<a rel="prev" href="${pagePath(page-1)}">Previous page</a>` : '';
 const next=hasMore ? `<a rel="next" href="${pagePath(page+1)}">Load more</a>` : '';
 return `${prev}<span>Page ${page}</span>${next}`;
}

export function renderGallery(template,rows,row,page){
 const items=rows.slice(0,pageSize).map(publicRow);
 const detail=row?publicRow(row):null;
 const next=rows.length>pageSize?page*pageSize:null;
 // Keep the initial HTML usable when scripts are disabled or /api/ is unavailable.
 const initial=scriptJSON({items,detail,next,pageSize,page});
 if(detail)template=template.replace('<h1>K-POP <span>WHAT IF</span></h1>','<p class="gallery-brand">K-POP <span>WHAT IF</span></p>');
 return template
  .replace(/<!-- SEO:START -->[\s\S]*?<!-- SEO:END -->/,()=>metadata(detail,items,page))
  .replace('<!-- GALLERY:START --><!-- GALLERY:END -->',()=>items.map(tileMarkup).join(''))
  .replace('<!-- DETAIL:START --><!-- DETAIL:END -->',()=>detailMarkup(detail))
  .replace('<!-- PAGES -->',()=>pageLinks(page,next!==null))
  .replace('<!-- INITIAL_DATA -->',()=>`<script id="initial-data" type="application/json">${initial}</script>`);
}

export function sitemap(rows){
 const pages=['/','/privacy/','/terms/'];
 const photos=rows.map(row=>{
  const date=new Date(row.created_at).toISOString();
  return `<url><loc>${base}${photoPath(row.id)}</loc><lastmod>${date}</lastmod><image:image><image:loc>${base}/media/${encodeURIComponent(row.id)}</image:loc></image:image></url>`;
 });
 // Reserve room for every photo URL before adding archive pages.
 for(let n=2;n<=Math.ceil(rows.length/pageSize)&&photos.length+pages.length<50000;n++)pages.push(pagePath(n));
 return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'
  +pages.map(path=>'<url><loc>'+base+path+'</loc></url>').join('')+photos.join('')+'</urlset>';
}

import {useRef} from "react"
import {Icon,useDesk} from "./DeskShared"
import {exactKinds,relations,type Network,type Vertex} from "./investigationMap"

type Props={map:Network,chosen:Vertex,pick:(key:string)=>void,tools:boolean,list:boolean,zoom:number}
type XY={x:number,y:number}

function curve(a:XY,b:XY){
  if(a.x===b.x)return "M"+a.x+" "+a.y+" V"+b.y
  const mid=(a.x+b.x)/2
  return "M"+a.x+" "+a.y+" C"+mid+" "+a.y+" "+mid+" "+b.y+" "+b.x+" "+b.y
}

export function GraphCanvas({map,chosen,pick,tools,list,zoom}:Props){
  const {tr,label}=useDesk()
  const frame=useRef<HTMLDivElement>(null)
  const nodes=map.columns.flat(),points=new Map<string,XY>()
  const touching=new Set([chosen.key])
  for(const l of map.links){
    if(l.source===chosen.key||l.target===chosen.key){
      touching.add(l.source);touching.add(l.target)
    }
  }
  map.columns.forEach((col,x)=>col.forEach((node,y)=>points.set(node.key,{x:150+300*x,y:(y+.5)*480/col.length})))
  function move(key:string,current:Vertex){
    const place=points.get(current.key)!
    const dx=key==="ArrowRight"?1:key==="ArrowLeft"?-1:0
    const dy=key==="ArrowUp"?-1:key==="ArrowDown"?1:0
    const candidates=nodes.filter(n=>{
      const to=points.get(n.key)!
      return dx?(to.x-place.x)*dx>0:to.x===place.x&&(to.y-place.y)*dy>0
    })
    function distance(n:Vertex){
      const to=points.get(n.key)!
      const linked=map.links.some(l=>(l.source===current.key&&l.target===n.key)||(l.target===current.key&&l.source===n.key))
      return (linked?0:dx?200:0)+Math.abs(to.x-place.x)+Math.abs(to.y-place.y)
    }
    const next=candidates.sort((a,b)=>distance(a)-distance(b))[0]
    if(next){
      pick(next.key)
      const button=frame.current?.querySelectorAll<HTMLButtonElement>("[data-node]")[nodes.indexOf(next)]
      button?.focus({preventScroll:true})
      button?.scrollIntoView({block:"nearest",inline:"nearest"})
    }
  }
  const headings=tools?[tr("Detection & planning","偵測與規劃"),tr("Review & practice","覆核與演練"),tr("Impact & handover","影響與交更")]:
    [tr("Sources","資料來源"),tr("Events","事件"),tr("Entities","關聯對象")]
  function vertex(node:Vertex){
    const pressed=node.key===chosen.key,lit=touching.has(node.key)
    const connected=map.links.filter(l=>l.source===node.key||l.target===node.key)
    return <button key={node.key} type="button" className={["graph-node",node.kind,node.tone,lit?"lit":""].join(" ")}
      title={node.title+" · "+node.detail} aria-label={node.title+" · "+node.detail} data-node={node.key}
      aria-pressed={pressed} onClick={()=>pick(node.key)}
      onKeyDown={e=>{
        if(!list&&["ArrowRight","ArrowLeft","ArrowUp","ArrowDown"].includes(e.key)){
          e.preventDefault();move(e.key,node)
        }
      }}>
      <span className="node-sign"><Icon id={node.icon} size={18}/></span>
      <span className="node-copy">
        <b>{node.kind==="tool"?node.title.split(/(?=[A-Z])/).map((part,i)=><span key={i}>{i>0&&<wbr/>}{part}</span>):node.title}</b>
        <small>{node.detail}</small>
        {list&&<small className="relationship-names">{connected.map(l=>{
          const other=nodes.find(n=>n.key===(l.target===node.key?l.source:l.target))!
          return label(relations[l.kind])+" · "+other.title
        }).join(" / ")}</small>}
      </span>
      {list&&<Icon id="right"/>}
    </button>
  }
  const height=Math.max(4,...map.columns.map(col=>col.length))*88
  return <div className={"graph-viewport"+(list?" reading":"")} ref={frame} role="region"
    aria-label={tr("Investigation relationships","個案關聯")} tabIndex={zoom&&!list?0:undefined}>
    <div className={"graph-scroll zoom-"+zoom}>
      {!list&&<div className="graph-headings">{headings.map(h=><span key={h}>{h}</span>)}</div>}
      <div className="graph-field" style={list?undefined:{height:height*(1+zoom*.25)}}>
        {!list&&<svg aria-hidden="true" className="graph-lines" viewBox="0 0 900 480" preserveAspectRatio="none">
          {map.links.map((l,i)=>{
            const a=points.get(l.source)!,b=points.get(l.target)!
            const active=l.source===chosen.key||l.target===chosen.key
            return <path d={curve(a,b)} key={i} vectorEffect="non-scaling-stroke" data-link={l.kind}
              className={(exactKinds.has(l.kind)?"solid":"reference")+(active?" lit":"")}/>
          })}
        </svg>}
        {map.columns.map((col,i)=><div className="graph-col" key={i}>
          {list&&<h3>{headings[i]}</h3>}
          {col.map(n=><div className="graph-slot" key={n.key}>{vertex(n)}</div>)}
        </div>)}
      </div>
    </div>
  </div>
}

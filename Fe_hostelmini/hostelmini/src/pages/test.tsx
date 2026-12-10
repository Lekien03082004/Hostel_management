import { useState } from "react"

export const Test = ()=>{
    const [a, setA] = useState<number>(0);
    const [b, setB] = useState(0);

    return (
        <>
        <h1 className="text-green-500">Học Viện Nông Nghiệp</h1>
        <input type="text" value={a} onChange={(e)=>setA(Number(e.target.value))}/>
        <h1>{a}</h1>
        </>
    )
}
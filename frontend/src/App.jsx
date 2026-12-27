import { useEffect, useRef, useState } from 'react'
import ReactMarkdown from "react-markdown"
import remarkGfm from "remark-gfm"

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function api(path, token, body) {
  const res = await fetch(API + path, {
    method: body ? 'POST' : 'GET',
    headers: { 'Content-Type': 'application/json', ...(token && { Authorization: `Bearer ${token}` }) },
    body: body && JSON.stringify(body),
  })
  if (!res.ok) throw new Error((await res.json()).detail?.[0]?.msg || 'Request failed')
  return res
}

function Auth({ onToken }) {
  const [signup, setSignup] = useState(true)
  const [error, setError] = useState('')
  async function submit(e) {
    e.preventDefault()
    const f = Object.fromEntries(new FormData(e.target))
    if (signup) Object.assign(f, { budget: Number(f.budget), allergens: f.allergens.split(',').filter(Boolean) })
    try {
      const res = await api(`/api/auth/${signup ? 'signup' : 'login'}`, null, f)
      onToken((await res.json()).token)
    } catch (err) { setError(err.message) }
  }
  return (
    <form className="auth" onSubmit={submit}>
      <h1>Twiggy Genie</h1>
      <input name="email" type="email" placeholder="Email" required />
      <input name="password" type="password" placeholder="Password (8+ characters)" minLength={8} required />
      {signup && <>
        <select name="city">{['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'].map(c => <option key={c}>{c}</option>)}</select>
        <select name="diet">{['veg', 'jain', 'eggetarian', 'nonveg'].map(d => <option key={d}>{d}</option>)}</select>
        <input name="allergens" placeholder="Allergies, comma separated" />
        <input name="budget" type="number" min="1" defaultValue="500" />
        <input name="address" placeholder="Address" />
      </>}
      <button>{signup ? 'Sign up' : 'Log in'}</button>
      <button type="button" className="link" onClick={() => setSignup(!signup)}>{signup ? 'I have an account' : 'Create an account'}</button>
      <p>{error}</p>
    </form>
  )
}

function Chat({ token, logout }) {
  const [items, setItems] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [cart, setCart] = useState({ items: [], total: 0 })
  const [orderId, setOrderId] = useState(null)
  const [order, setOrder] = useState(null)
  const logEndRef = useRef(null)
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [items, busy])
  const loadCart = () => api('/api/cart', token).then(r => r.json()).then(setCart).catch(() => {})
  useEffect(() => { loadCart() }, [])
  useEffect(() => {
    if (!orderId) return
    const poll = () => api(`/api/orders/${orderId}`, token).then(r => r.json()).then(setOrder).catch(() => {})
    poll()
    const timer = setInterval(poll, 5000)
    return () => clearInterval(timer)
  }, [orderId])

  function handle(ev) {
    if (ev.type === 'text') setItems(list => {
      const last = list.at(-1)
      return last?.role === 'genie'
        ? [...list.slice(0, -1), { ...last, text: last.text + ev.text }]
        : [...list, { role: 'genie', text: ev.text }]
    })
    if (ev.type === 'tool') { setItems(list => [...list, { role: 'tool', ...ev }]); loadCart() }
    if (ev.type === 'order') setOrderId(ev.order_id)
  }

  async function send(message) {
    if (!message.trim() || busy) return
    setBusy(true); setText('')
    setItems(list => [...list, { role: 'user', text: message }])
    try {
      const reader = (await api('/api/genie/chat', token, { message })).body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer = ''
      for (;;) {
        const { value, done } = await reader.read()
        if (done) break
        const parts = (buffer + value).split('\n\n')
        buffer = parts.pop()
        parts.forEach(p => handle(JSON.parse(p.slice(6))))
      }
    } catch (err) { handle({ type: 'text', text: err.message }) }
    await loadCart(); setBusy(false)
  }

  return (
    <main>
      <section className="chat">
        <header><b>Twiggy Genie</b><button className="link" onClick={logout}>Log out</button></header>
        <div className="log">
          {items.map((m, i) => m.role === 'tool'
            ? <details key={i}><summary>{m.result?.error ? '✗' : '✓'} {m.name}</summary><pre>{JSON.stringify({ args: m.args, result: m.result }, null, 1)}</pre></details>
            : m.role === 'genie'
              ? <div key={i} className="genie markdown-body"><ReactMarkdown remarkPlugins={[remarkGfm]}>{m.text}</ReactMarkdown></div>
              : <div key={i} className={m.role}>{m.text}</div>)}
          {busy && <div>…</div>}
          <div ref={logEndRef} />
        </div>
        <form onSubmit={e => { e.preventDefault(); send(text) }}>
          <input value={text} onChange={e => setText(e.target.value)} placeholder="Something spicy under ₹300" />
          <button disabled={busy}>Send</button>
        </form>
      </section>
      <aside>
        <h2>Cart</h2>
        {cart.items.length === 0 && <p>Empty</p>}
        {cart.items.map(i => <p key={i.dish_id}>{i.quantity} × {i.name} <b>₹{i.line_total}</b></p>)}
        {cart.items.length > 0 && <h3>Total ₹{cart.total} · ~{cart.eta_minutes} min</h3>}
        {order && <p>Order #{order.order_id}: <b>{order.status.replaceAll('_', ' ')}</b></p>}
      </aside>
    </main>
  )
}

export default function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem('token'))
  const save = value => {
    value ? sessionStorage.setItem('token', value) : sessionStorage.removeItem('token')
    setToken(value)
  }
  return token ? <Chat token={token} logout={() => save(null)} /> : <Auth onToken={save} />
}

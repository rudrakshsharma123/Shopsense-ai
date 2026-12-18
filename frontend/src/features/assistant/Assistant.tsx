import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { getJson, send } from '../../services/api'
import type { Product } from '../../types/catalog'
import { Notice, price, stock } from '../products/parts'

type Recommendation = { product: Product; reasons: string[]; tradeoffs: string[] }
type Comparison = {
  products: Product[]
  rows: { spec: string; values: (string | number | boolean | null)[]; differs: boolean }[]
  notes: string[]
}
type Reviews = {
  product: Product
  count: number
  average: number | null
  note: string | null
  themes: { label: string; sentiment: string; review_ids: string[] }[]
  reviews: { id: string; rating: number; text: string }[]
}
type Message = {
  role: string
  text: string
  recommendations?: Recommendation[]
  comparison?: Comparison | null
  reviews?: Reviews | null
}
const cell = (v: string | number | boolean | null) =>
  v === null ? 'not specified' : v === true ? 'yes' : v === false ? 'no' : v

function CompareTable({ data }: { data: Comparison }) {
  return (
    <div className="mt-2 overflow-x-auto rounded-lg bg-white p-3">
      <table className="w-full text-left text-sm">
        <thead>
          <tr>
            <th scope="col">Spec</th>
            {data.products.map((p) => (
              <th scope="col" key={p.id}>
                {p.name} <span className="font-normal">{price(p)}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((r) => (
            <tr key={r.spec} className={r.differs ? 'bg-amber-50' : ''}>
              <th scope="row">{r.spec.replaceAll('_', ' ')}</th>
              {r.values.map((v, i) => (
                <td key={i}>{cell(v)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {data.notes.map((n) => (
        <p key={n} className="mt-2 text-sm">
          {n}
        </p>
      ))}
      <p className="text-xs text-slate-500">Highlighted rows differ. Demo products.</p>
    </div>
  )
}

function ReviewBox({ data }: { data: Reviews }) {
  const text = (ids: string[]) =>
    data.reviews
      .filter((r) => ids.includes(r.id))
      .map((r) => `“${r.text}”`)
      .join(' ')
  return (
    <div className="mt-2 rounded-lg bg-white p-3 text-sm">
      <p className="font-semibold">
        {data.product.name}: {data.count} demo review(s)
        {data.average !== null && `, average ${data.average}/5`}
      </p>
      {data.note && <p>{data.note}</p>}
      {data.themes.map((t) => (
        <p key={t.label} className="mt-1">
          <b>
            {t.sentiment === 'positive' ? 'Positive' : 'Complaint'}: {t.label}
          </b>{' '}
          ({t.review_ids.length} review(s)) {text(t.review_ids)}
        </p>
      ))}
      {data.note?.includes('unavailable') &&
        data.reviews.map((r) => (
          <p key={r.id}>
            {r.rating}/5 “{r.text}”
          </p>
        ))}
    </div>
  )
}
type History = { conversation_id: string | null; messages: Message[] }

function Bubble({ message }: { message: Message }) {
  const mine = message.role === 'user'
  return (
    <li className={mine ? 'text-right' : ''}>
      <p
        className={`inline-block rounded-lg px-3 py-2 ${mine ? 'bg-blue-700 text-white' : 'bg-white'}`}
      >
        {message.text}
      </p>
      {message.comparison && <CompareTable data={message.comparison} />}
      {message.reviews && <ReviewBox data={message.reviews} />}
      <div className="mt-2 grid gap-3 sm:grid-cols-2">
        {message.recommendations?.map(({ product, reasons, tradeoffs }) => (
          <Link key={product.id} to={`/products/${product.id}`} className="rounded-lg bg-white p-4">
            <h2 className="font-semibold">{product.name}</h2>
            <p className="font-bold">{price(product)}</p>
            <p className="text-sm">{stock(product)}. Demo product.</p>
            <p className="mt-2 text-sm">{reasons.join(' · ')}</p>
            {tradeoffs.length > 0 && (
              <p className="mt-1 text-sm text-slate-500">Trade-offs: {tradeoffs.join(', ')}</p>
            )}
          </Link>
        ))}
      </div>
    </li>
  )
}

function Chat({ history }: { history: History }) {
  const [id, setId] = useState(history.conversation_id)
  const [messages, setMessages] = useState(history.messages)
  const [text, setText] = useState('')
  const chat = useMutation({
    mutationFn: (message: string) =>
      send<{ conversation_id: string; reply: string } & Omit<Message, 'role' | 'text'>>(
        'POST',
        '/ai/chat',
        { message, conversation_id: id },
      ),
    onSuccess: (data, message) => {
      setId(data.conversation_id)
      setMessages((old) => [
        ...old,
        { role: 'user', text: message },
        { role: 'assistant', text: data.reply, ...data },
      ])
      setText('')
    },
  })
  return (
    <div className="max-w-3xl">
      <button
        className="underline"
        disabled={chat.isPending}
        onClick={() => {
          setId(null)
          setMessages([])
          chat.reset()
        }}
      >
        New chat
      </button>
      {messages.length === 0 && (
        <p className="my-4">
          Try “laptop under 60000 with 16 GB RAM”, then “compare the first two” or “what do reviews
          say about the first?”.
        </p>
      )}
      <ul aria-live="polite" className="my-4 space-y-4">
        {messages.map((m, i) => (
          <Bubble key={i} message={m} />
        ))}
      </ul>
      {chat.isPending && <p role="status">Searching the catalogue…</p>}
      <p role="alert">{chat.error?.message}</p>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim() && !chat.isPending) chat.mutate(text.trim())
        }}
      >
        <input
          className="flex-1"
          aria-label="Message"
          placeholder="Search, compare or ask about reviews"
          maxLength={500}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button className="rounded-md bg-blue-700 px-4 text-white" disabled={chat.isPending}>
          Send
        </button>
      </form>
    </div>
  )
}

export function AssistantPage() {
  const history = useQuery({
    queryKey: ['chat'],
    queryFn: () => getJson<History>('/ai/conversations/latest'),
    retry: false,
    gcTime: 0,
  })
  if (history.isPending) return <Notice text="Loading chat…" />
  if (history.isError) return <Link to="/account">Log in to use the assistant</Link>
  return <Chat history={history.data} />
}

import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { getJson, send } from '../../services/api'
import type { Product } from '../../types/catalog'
import { Notice, price, stock } from '../products/parts'

type Recommendation = { product: Product; reasons: string[]; tradeoffs: string[] }
type Message = { role: string; text: string; recommendations?: Recommendation[] }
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
      send<{ conversation_id: string; reply: string; recommendations: Recommendation[] }>(
        'POST',
        '/ai/chat',
        { message, conversation_id: id },
      ),
    onSuccess: (data, message) => {
      setId(data.conversation_id)
      setMessages((old) => [
        ...old,
        { role: 'user', text: message },
        { role: 'assistant', text: data.reply, recommendations: data.recommendations },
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
      {messages.length === 0 && <p className="my-4">Try “laptop under 60000 with 16 GB RAM”.</p>}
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
          placeholder="What do you need?"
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

import { useQuery } from '@tanstack/react-query'
import { getReadiness } from '../services/api'

export function StatusPage() {
  const { isPending, isError, error, refetch } = useQuery({
    queryKey: ['readiness'],
    queryFn: getReadiness,
    retry: false,
  })
  const message = isPending
    ? 'Checking the store services…'
    : !isError
      ? 'The API and database are connected.'
      : error.message === 'database'
        ? 'The API is running, but MongoDB is unreachable. Check MONGODB_URI.'
        : 'The API is unreachable. Start the backend on port 8000.'

  return (
    <main className="mx-auto max-w-xl px-6 py-20">
      <h1 className="text-4xl font-bold tracking-tight">ShopSense AI</h1>
      <p role="status" className="mt-4 text-lg">
        {message}
      </p>
      <button
        onClick={() => refetch()}
        className="mt-6 rounded-md bg-blue-700 px-4 py-2 font-medium text-white hover:bg-blue-800 focus-visible:outline-2 focus-visible:outline-offset-2"
      >
        Check again
      </button>
    </main>
  )
}

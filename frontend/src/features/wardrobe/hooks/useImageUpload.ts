import { useMutation, useQuery } from '@tanstack/react-query'
import { apiGet, apiWrite } from '../../../lib/api'
import { ACCEPTED_IMAGE_TYPES, MAX_IMAGE_BYTES } from '../constants'

interface Suggestion {
  clothing_type: string
  category: string
  score: number
}

export interface ImageRecord {
  id: string
  status: 'pending' | 'uploaded' | 'processing' | 'ready' | 'failed' | 'deleting'
  classification_status: 'pending' | 'processing' | 'completed' | 'failed'
  classification_result: { suggestions?: Suggestion[] } | null
}

interface UploadTicket {
  image: ImageRecord
  upload_url: string
  headers: Record<string, string>
}

const POLL_MS = 1500

const isSettled = (image?: ImageRecord) =>
  image?.status === 'failed' ||
  (image?.status === 'ready' && ['completed', 'failed'].includes(image.classification_status))

async function uploadFile(file: File): Promise<ImageRecord> {
  if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) throw new Error('Choose a JPEG, PNG or WebP image.')
  if (file.size > MAX_IMAGE_BYTES) throw new Error('Choose an image under 10 MB.')

  const ticket = await apiWrite<UploadTicket>('POST', '/api/v1/images/uploads', {
    original_filename: file.name,
    content_type: file.type,
    size_bytes: file.size,
  })
  const stored = await fetch(ticket.upload_url, { method: 'PUT', headers: ticket.headers, body: file })
  if (!stored.ok) throw new Error('The image could not be uploaded. Try again.')
  return apiWrite<ImageRecord>('POST', `/api/v1/images/${ticket.image.id}/complete`)
}

/** Uploads a photo and follows it until the classifier has finished. */
export function useImageUpload() {
  const upload = useMutation({ mutationFn: uploadFile })
  const imageId = upload.data?.id

  const { data: image } = useQuery({
    queryKey: ['image', imageId],
    queryFn: () => apiGet<ImageRecord>(`/api/v1/images/${imageId}`),
    enabled: Boolean(imageId),
    refetchInterval: (query) => (isSettled(query.state.data) ? false : POLL_MS),
  })

  return {
    start: upload.mutate,
    isUploading: upload.isPending,
    uploadError: upload.error,
    image: image ?? upload.data,
  }
}

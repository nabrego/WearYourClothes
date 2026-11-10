import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Dialog } from '../../../components/Dialog'
import { ItemImage } from '../../../components/ItemImage'
import { ErrorNotice } from '../../../components/Status'
import { apiWrite } from '../../../lib/api'
import { humanize, toIsoDate } from '../../../lib/format'
import { queryKeys } from '../../../lib/queries'
import type { ClothingItem } from '../../../lib/types'
import { ACCEPTED_IMAGE_TYPES, FORMALITIES, STATUSES, TYPES_BY_CATEGORY, WARMTH_LEVELS, categoryOf } from '../constants'
import { useImageUpload } from '../hooks/useImageUpload'
import type { ImageRecord } from '../hooks/useImageUpload'

function imageStatusText(image: ImageRecord | undefined, isUploading: boolean, editing: boolean, suggestion?: string): string {
  if (isUploading) return 'Uploading your photo.'
  if (!image) return editing ? 'Choose a new photo only if you want to replace this one.' : 'Add a photo to get a suggested type.'
  if (image.status === 'failed') return 'This photo could not be processed. Choose another one.'
  if (image.status !== 'ready') return 'Checking your photo. You can keep filling out the form.'
  if (image.classification_status === 'failed') return 'This photo could not be classified. Choose a type below.'
  if (image.classification_status !== 'completed') return 'Classifying your photo. You can keep filling out the form.'
  return suggestion
    ? `Classified as: ${humanize(suggestion)}. Change the type below if that's wrong.`
    : 'This photo could not be classified. Choose a type below.'
}

function usePreviewUrl(file: File | null): string | null {
  const [url, setUrl] = useState<{ file: File; href: string } | null>(null)

  useEffect(() => {
    if (!file) return
    const href = URL.createObjectURL(file)
    const frame = requestAnimationFrame(() => setUrl({ file, href }))
    return () => {
      cancelAnimationFrame(frame)
      URL.revokeObjectURL(href)
    }
  }, [file])

  return url && url.file === file ? url.href : null
}

/** Adds a new item, or edits `item` when one is given. */
export function ItemFormDialog({ item, onClose }: { item?: ClothingItem; onClose: () => void }) {
  const queryClient = useQueryClient()
  const { start, isUploading, uploadError, image } = useImageUpload()
  const [file, setFile] = useState<File | null>(null)
  const [chosenType, setChosenType] = useState<string | null>(item?.clothing_type ?? null)
  const preview = usePreviewUrl(file)
  const editing = Boolean(item)

  const suggestion = image?.classification_result?.suggestions?.[0]?.clothing_type
  const classifierFinished =
    image?.status === 'ready' && ['completed', 'failed'].includes(image.classification_status)
  // The classifier's answer fills the type in, and the user can correct it before saving.
  const clothingType = chosenType ?? suggestion ?? ''
  // Editing can keep the current photo. A new photo has to finish processing first.
  const photoReady = file ? classifierFinished : editing

  const save = useMutation({
    mutationFn: (body: Record<string, unknown>) =>
      item
        ? apiWrite('PATCH', `/api/v1/clothing-items/${item.id}`, body)
        : apiWrite('POST', '/api/v1/clothing-items/', body),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.clothingItems }),
        // Outfits embed their items, so names and photos there change too.
        queryClient.invalidateQueries({ queryKey: queryKeys.outfits }),
      ])
      onClose()
    },
  })

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const body: Record<string, unknown> = {
      name: form.get('name'),
      category: categoryOf(clothingType),
      clothing_type: clothingType,
      purchase_price: form.get('purchase_price'),
      purchase_date: form.get('purchase_date'),
      warmth_level: form.get('warmth_level') || null,
      formality: form.get('formality') || null,
    }
    if (file && image) body.image_id = image.id
    if (item) body.status = form.get('status')
    save.mutate(body)
  }

  const savingLabel = editing ? 'Save changes' : 'Add item'

  return (
    <Dialog title={item ? `Edit ${item.name}` : 'Add a clothing item'} onClose={onClose}>
      <form className="form" onSubmit={submit}>
        {item && !preview && (
          <div className="current-photo">
            <ItemImage item={item} />
          </div>
        )}
        <label className="field">
          {editing ? 'Replace photo (optional)' : 'Photo'}
          <input
            type="file"
            required={!editing}
            accept={ACCEPTED_IMAGE_TYPES.join(',')}
            onChange={(event) => {
              const next = event.target.files?.[0]
              if (!next) return
              setFile(next)
              setChosenType(null)
              start(next)
            }}
          />
        </label>
        {preview && <img className="upload-preview" src={preview} alt="Selected clothing item" />}
        <p className="hint" role="status">{imageStatusText(image, isUploading, editing, suggestion)}</p>
        {uploadError && <ErrorNotice error={uploadError} />}

        <label className="field">
          Name
          <input name="name" required maxLength={100} defaultValue={item?.name} />
        </label>
        {(classifierFinished || (editing && !file)) && (
          <label className="field">
            Type
            <select required value={clothingType} onChange={(event) => setChosenType(event.target.value)}>
              <option value="" disabled>Choose a type</option>
              {Object.entries(TYPES_BY_CATEGORY).map(([category, types]) => (
                <optgroup key={category} label={humanize(category)}>
                  {types.map((type) => <option key={type} value={type}>{humanize(type)}</option>)}
                </optgroup>
              ))}
            </select>
          </label>
        )}
        <div className="field-row">
          <label className="field">
            Price paid
            <input
              name="purchase_price"
              type="number"
              min="0"
              max="99999.99"
              step="0.01"
              required
              defaultValue={item?.purchase_price ?? undefined}
            />
          </label>
          <label className="field">
            Purchase date
            <input
              name="purchase_date"
              type="date"
              required
              max={toIsoDate(new Date())}
              defaultValue={item?.purchase_date ?? undefined}
            />
          </label>
        </div>
        <div className="field-row">
          <label className="field">
            Warmth
            <select name="warmth_level" defaultValue={item?.warmth_level ?? ''}>
              <option value="">Not set</option>
              {WARMTH_LEVELS.map((level) => <option key={level} value={level}>{humanize(level)}</option>)}
            </select>
          </label>
          <label className="field">
            Formality
            <select name="formality" defaultValue={item?.formality ?? ''}>
              <option value="">Not set</option>
              {FORMALITIES.map((level) => <option key={level} value={level}>{humanize(level)}</option>)}
            </select>
          </label>
          {item && (
            <label className="field">
              Status
              <select name="status" defaultValue={item.status}>
                {STATUSES.map((status) => <option key={status} value={status}>{humanize(status)}</option>)}
              </select>
            </label>
          )}
        </div>
        {item && (
          <p className="hint">Retired and donated items stay in your history but can't be added to new outfits.</p>
        )}

        {save.error && <ErrorNotice error={save.error} />}
        <div className="actions">
          <button type="submit" className="button" disabled={!photoReady || !clothingType || save.isPending}>
            {save.isPending ? 'Saving' : photoReady || !image ? savingLabel : 'Waiting for photo'}
          </button>
        </div>
      </form>
    </Dialog>
  )
}

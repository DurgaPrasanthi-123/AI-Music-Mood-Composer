export function downloadBlobFile(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export function exportMetadataJson(composition) {
  if (!composition) return;
  const slug = (composition.metadata?.suggested_title || 'composition')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  downloadBlobFile(JSON.stringify(composition, null, 2), `${slug}-metadata.json`, 'application/json');
}

export function exportTrackMetadataJson(track) {
  if (!track) return;
  const slug = (track.title || 'track')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  downloadBlobFile(
    JSON.stringify({ title: track.title, prompt_used: track.prompt_used, tags: track.tags, metadata: track.metadata }, null, 2),
    `${slug}-metadata.json`,
    'application/json'
  );
}

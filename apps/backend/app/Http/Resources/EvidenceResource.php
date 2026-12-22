<?php

namespace App\Http\Resources;

use App\Models\Evidence;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

/**
 * Matches docs/openapi.yaml (#/components/schemas/Evidence).
 *
 * @mixin Evidence
 */
class EvidenceResource extends JsonResource
{
    /**
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'report_id' => $this->report_id,
            'file_name' => $this->file_name,
            'file_path' => $this->file_path,
            'file_type' => $this->file_type,
            'mime_type' => $this->mime_type,
            'file_size_bytes' => $this->file_size_bytes,
            'sha256_hash' => $this->sha256_hash,
            'extracted_text' => $this->extracted_text,
            'created_at' => $this->created_at?->toIso8601String(),
        ];
    }
}

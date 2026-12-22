<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Concerns\HasUuids;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class Evidence extends Model
{
    use HasUuids;

    protected $table = 'evidences';

    public $timestamps = false;

    protected $fillable = [
        'report_id',
        'file_name',
        'file_path',
        'file_type',
        'mime_type',
        'file_size_bytes',
        'sha256_hash',
        'extracted_text',
    ];

    protected function casts(): array
    {
        return [
            'file_size_bytes' => 'integer',
            'created_at' => 'datetime',
        ];
    }

    public function report(): BelongsTo
    {
        return $this->belongsTo(Report::class);
    }
}

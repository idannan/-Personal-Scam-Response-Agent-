<?php

namespace App\Http\Requests\Report;

use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Http\UploadedFile;
use Illuminate\Validation\Validator;

/**
 * Validates report creation and uploaded evidence files against BR-01 (FSD-02).
 *
 * - Images (jpg, jpeg, png, webp): max 10 MB (10 * 1024 * 1024 bytes)
 * - PDF (pdf): max 15 MB (15 * 1024 * 1024 bytes)
 * - Documents (docx, txt): max 15 MB (15 * 1024 * 1024 bytes)
 */
class CreateReportRequest extends FormRequest
{
    public const IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp'];

    public const DOCUMENT_EXTENSIONS = ['pdf', 'docx', 'txt'];

    public const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

    public const MAX_DOCUMENT_BYTES = 15 * 1024 * 1024;

    public function authorize(): bool
    {
        return true;
    }

    /**
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'title' => ['required', 'string', 'max:255'],
            'category' => ['required', 'string', 'max:100'],
            'description' => ['nullable', 'string'],
            'incident_date' => ['nullable', 'date'],
            'evidence_files' => ['required', 'array', 'min:1'],
            'evidence_files.*' => ['required', 'file'],
        ];
    }

    /**
     * @return array<int, callable(Validator): void>
     */
    public function after(): array
    {
        return [
            function (Validator $validator): void {
                $files = $this->file('evidence_files', []);
                if (! is_array($files)) {
                    return;
                }

                self::validateEvidenceFiles($validator, $files, 'evidence_files');
            },
        ];
    }

    /**
     * Shared BR-01 validation helper reused by UploadEvidenceRequest.
     *
     * @param  array<int, UploadedFile|mixed>  $files
     */
    public static function validateEvidenceFiles(Validator $validator, array $files, string $field): void
    {
        $allowed = array_merge(self::IMAGE_EXTENSIONS, self::DOCUMENT_EXTENSIONS);

        foreach ($files as $index => $file) {
            if (! $file instanceof UploadedFile) {
                continue;
            }

            $extension = strtolower($file->getClientOriginalExtension());
            $size = (int) ($file->getSize() ?? 0);
            $key = "{$field}.{$index}";

            if (! in_array($extension, $allowed, true)) {
                $validator->errors()->add(
                    $key,
                    'Unsupported file type. Allowed extensions: JPG, JPEG, PNG, WEBP, PDF, DOCX, TXT (BR-01).'
                );

                continue;
            }

            if (in_array($extension, self::IMAGE_EXTENSIONS, true) && $size > self::MAX_IMAGE_BYTES) {
                $validator->errors()->add(
                    $key,
                    'Image files must not exceed 10 MB (BR-01).'
                );
            }

            if (in_array($extension, self::DOCUMENT_EXTENSIONS, true) && $size > self::MAX_DOCUMENT_BYTES) {
                $validator->errors()->add(
                    $key,
                    'Document files (PDF, DOCX, TXT) must not exceed 15 MB (BR-01).'
                );
            }
        }
    }
}

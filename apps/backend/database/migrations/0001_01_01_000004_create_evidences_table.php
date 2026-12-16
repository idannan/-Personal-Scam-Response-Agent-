<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('evidences', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->foreignUuid('report_id')->constrained('reports')->cascadeOnDelete();
            $table->string('file_name', 255);
            $table->string('file_path', 512);
            $table->string('file_type', 50);
            $table->string('mime_type', 100);
            $table->bigInteger('file_size_bytes');
            $table->string('sha256_hash', 64);
            $table->text('extracted_text')->nullable();
            $table->timestampTz('created_at')->useCurrent();

            $table->index('report_id', 'idx_evidences_report_id');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('evidences');
    }
};

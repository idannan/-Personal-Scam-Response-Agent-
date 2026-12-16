<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('risk_assessments', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->foreignUuid('report_id')->constrained('reports')->cascadeOnDelete();
            // ERD 1:1 — one successful investigation produces exactly one assessment.
            $table->foreignUuid('investigation_id')->unique()
                ->constrained('investigations')->cascadeOnDelete();
            $table->integer('risk_score')->nullable();
            $table->string('risk_level', 30);
            $table->float('confidence_score')->nullable();
            $table->jsonb('risk_indicators');
            $table->text('summary');
            $table->timestampTz('created_at')->useCurrent();
        });

        DB::statement(<<<'SQL'
            ALTER TABLE risk_assessments ADD CONSTRAINT risk_assessments_risk_score_check
            CHECK (risk_score BETWEEN 0 AND 100)
            SQL);
        DB::statement(<<<'SQL'
            ALTER TABLE risk_assessments ADD CONSTRAINT risk_assessments_confidence_score_check
            CHECK (confidence_score BETWEEN 0.0 AND 1.0)
            SQL);
        DB::statement(<<<'SQL'
            ALTER TABLE risk_assessments ADD CONSTRAINT risk_assessments_risk_level_check
            CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'UNDETERMINED'))
            SQL);
    }

    public function down(): void
    {
        Schema::dropIfExists('risk_assessments');
    }
};

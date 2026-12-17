<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('blacklist_entries', function (Blueprint $table) {
            $table->uuid('id')->primary()->default(DB::raw('gen_random_uuid()'));
            $table->string('entity_type', 20);
            $table->string('entity_value', 64);
            $table->string('scam_category', 100)->default('Scam');
            $table->integer('report_count')->default(1);
            $table->timestampTz('created_at')->useCurrent();

            $table->unique(['entity_type', 'entity_value'], 'idx_blacklist_entries_unique');
        });

        DB::statement(<<<'SQL'
            ALTER TABLE blacklist_entries ADD CONSTRAINT blacklist_entries_entity_type_check
            CHECK (entity_type IN ('bank_account', 'phone'))
            SQL);
        DB::statement(<<<'SQL'
            ALTER TABLE blacklist_entries ADD CONSTRAINT blacklist_entries_report_count_check
            CHECK (report_count >= 0)
            SQL);
    }

    public function down(): void
    {
        Schema::dropIfExists('blacklist_entries');
    }
};

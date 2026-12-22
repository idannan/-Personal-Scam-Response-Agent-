<?php

use App\Http\Controllers\Api\V1\AuthController;
use App\Http\Controllers\Api\V1\ReportController;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->group(function (): void {
    Route::prefix('auth')->group(function (): void {
        Route::post('register', [AuthController::class, 'register'])->name('auth.register');
        Route::post('login', [AuthController::class, 'login'])->name('auth.login');

        Route::middleware('auth:api')->group(function (): void {
            Route::get('me', [AuthController::class, 'me'])->name('auth.me');
            Route::post('refresh', [AuthController::class, 'refresh'])->name('auth.refresh');
            Route::post('logout', [AuthController::class, 'logout'])->name('auth.logout');
        });
    });

    Route::middleware('auth:api')->prefix('reports')->group(function (): void {
        Route::get('/', [ReportController::class, 'index'])->name('reports.index');
        Route::post('/', [ReportController::class, 'store'])->name('reports.store');
        Route::get('{report}', [ReportController::class, 'show'])->name('reports.show');
        Route::post('{report}/evidences', [ReportController::class, 'uploadEvidences'])->name('reports.evidences.store');
    });
});

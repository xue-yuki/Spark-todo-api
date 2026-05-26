<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;

/**
 * ChatbotController
 *
 * Bertindak sebagai PROXY dari Laravel ke Python Sparky service.
 * Python service berjalan di port 8001 (ai_service/app.py).
 *
 * Kenapa proxy? Agar client (Android/Frontend) tetap hanya
 * berkomunikasi ke satu base URL (Laravel :8000), dan autentikasi
 * Sanctum tetap dihandle di sini.
 */
class ChatbotController extends Controller
{
    private string $pythonServiceUrl;

    public function __construct()
    {
        $this->pythonServiceUrl = rtrim(config('services.sparky.url', 'http://localhost:8001'), '/');
    }

    /**
     * Forward pesan chat ke Python Sparky service.
     * POST /api/ai/chat
     */
    public function chat(Request $request)
    {
        $request->validate([
            'message'           => 'required|string|max:1000',
            'history'           => 'nullable|array',
            'history.*.role'    => 'required_with:history|in:user,model',
            'history.*.content' => 'required_with:history|string',
        ]);

        return $this->forwardToPython('/chat', $request, 'POST');
    }

    /**
     * Suggested questions dari Python service.
     * GET /api/ai/suggestions
     */
    public function suggestions(Request $request)
    {
        return $this->forwardToPython('/suggestions', $request, 'GET');
    }

    /**
     * Health check — cek status Python service.
     * GET /api/ai/health  (PUBLIC - tidak butuh auth)
     */
    public function health()
    {
        try {
            $response = Http::timeout(5)->get("{$this->pythonServiceUrl}/health");
            return response()->json($response->json(), $response->status());
        } catch (\Exception $e) {
            return response()->json([
                'success' => false,
                'data'    => [
                    'status'  => 'offline',
                    'message' => '🔴 Sparky service tidak berjalan. Jalankan: cd ai_service && python run.py',
                ],
            ], 503);
        }
    }

    /**
     * Helper: forward request ke Python service dengan Bearer token.
     */
    private function forwardToPython(string $path, Request $request, string $method)
    {
        $token = $request->bearerToken();

        try {
            $http = Http::timeout(30)->withHeaders([
                'Authorization' => "Bearer {$token}",
                'Content-Type'  => 'application/json',
            ]);

            $url = "{$this->pythonServiceUrl}{$path}";

            $response = match (strtoupper($method)) {
                'POST'  => $http->post($url, $request->only(['message', 'history'])),
                default => $http->get($url),
            };

            return response()->json($response->json(), $response->status());

        } catch (\Illuminate\Http\Client\ConnectionException $e) {
            Log::error("Sparky Python service tidak bisa dihubungi: {$e->getMessage()}");
            return response()->json([
                'success' => false,
                'message' => 'Sparky sedang offline 😴 Pastikan Python service sudah berjalan: cd ai_service && python run.py',
            ], 503);

        } catch (\Exception $e) {
            Log::error("Sparky proxy error: {$e->getMessage()}");
            return response()->json([
                'success' => false,
                'message' => 'Terjadi kesalahan pada server. Coba lagi ya! 😊',
            ], 500);
        }
    }
}

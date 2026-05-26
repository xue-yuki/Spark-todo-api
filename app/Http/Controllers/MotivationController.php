<?php

namespace App\Http\Controllers;

use App\Models\Motivation;
use Illuminate\Http\Request;

class MotivationController extends Controller
{
    // 1. Fungsi untuk menampilkan semua kata motivasi
    public function index()
    {
        $motivasi = Motivation::all();
        return response()->json([
            'success' => true,
            'message' => 'Daftar kata motivasi berhasil diambil',
            'data' => $motivasi
        ], 200);
    }

    // 2. Fungsi untuk menambah kata motivasi baru
    public function store(Request $request)
    {
        $request->validate([
            'isi_motivasi' => 'required',
        ]);

        $motivasi = Motivation::create([
            'isi_motivasi' => $request->isi_motivasi,
            'penulis' => $request->penulis ?? 'Anonim'
        ]);

        return response()->json([
            'success' => true,
            'message' => 'Kata motivasi baru berhasil ditambahkan!',
            'data' => $motivasi
        ], 201);
    }
}
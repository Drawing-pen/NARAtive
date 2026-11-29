# Mengatur masa berlaku paket sebuah akun di Fly untuk uji email pengingat dan kembali ke Standard.
# Contoh dari folder proyek:
#   .\deploy\fly\atur-langganan.ps1 -Email akun@contoh.com -Paket middle -Hari 2
#   .\deploy\fly\atur-langganan.ps1 -Email akun@contoh.com -Paket middle -Hari -1 -Kirim
param(
    [Parameter(Mandatory = $true)][string]$Email,
    [ValidateSet('free', 'middle', 'high')][string]$Paket = 'middle',
    [Parameter(Mandatory = $true)][double]$Hari,
    [switch]$Kirim,
    [string]$App = 'narative-api-ipl26'
)

$hari = $Hari.ToString([System.Globalization.CultureInfo]::InvariantCulture)
Write-Host "Mengatur $Email menjadi $Paket, berakhir $hari hari dari sekarang..."
flyctl ssh console -a $App -C "python -W ignore -m app.tools.atur_tier $Email $Paket $hari"

if ($Kirim) {
    Write-Host "Menjalankan pengirim email sekarang (tanpa menunggu penjadwal)..."
    flyctl ssh console -a $App -C "python -W ignore -m app.tools.jalankan_penjadwal"
}
else {
    Write-Host "Penjadwal di server memeriksa tiap 60 menit. Tambahkan -Kirim untuk memicunya sekarang."
}

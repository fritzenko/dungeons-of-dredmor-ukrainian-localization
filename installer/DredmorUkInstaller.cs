using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Dungeons of Dredmor — Українізатор")]
[assembly: AssemblyDescription("Повна українська локалізація Dungeons of Dredmor (базова гра + 2 DLC + шрифт + 378 UI-графік + бінарний патч)")]
[assembly: AssemblyProduct("Dungeons of Dredmor — Українізатор")]
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyFileVersion("1.1.0.0")]

namespace DredmorUkInstaller
{
    // =========================================================================
    // Embedded Patch Payload Structures
    // =========================================================================

    internal sealed class FileEntry
    {
        public string RelPath;
        public byte[] Data;
    }

    internal sealed class ExeHunk
    {
        public uint Offset;
        public byte[] Data;
    }

    internal sealed class UkPatchPayload
    {
        public string Version;
        public int TotalStrings;
        public byte[] FontData;
        public List<FileEntry> XmlFiles = new List<FileEntry>();
        public List<FileEntry> PngFiles = new List<FileEntry>();
        public byte[] OrigExeSha256;
        public byte[] PatchedExeSha256;
        public uint OrigExeSize;
        public uint PatchedExeSize;
        public List<ExeHunk> ExeHunks = new List<ExeHunk>();

        public static UkPatchPayload LoadEmbedded()
        {
            Assembly asm = Assembly.GetExecutingAssembly();
            Stream raw = asm.GetManifestResourceStream("uk_patch_payload.dat");
            if (raw == null)
            {
                string[] names = asm.GetManifestResourceNames();
                for (int i = 0; i < names.Length; i++)
                {
                    if (names[i].EndsWith("uk_patch_payload.dat", StringComparison.OrdinalIgnoreCase))
                    {
                        raw = asm.GetManifestResourceStream(names[i]);
                        break;
                    }
                }
            }
            if (raw == null)
                throw new InvalidOperationException("Внутрішній ресурс uk_patch_payload.dat не знайдено у виконуваному файлі.");

            using (raw)
            using (GZipStream gz = new GZipStream(raw, CompressionMode.Decompress))
            using (MemoryStream ms = new MemoryStream())
            {
                gz.CopyTo(ms);
                ms.Position = 0;
                using (BinaryReader br = new BinaryReader(ms, Encoding.UTF8))
                {
                    string magic = Encoding.ASCII.GetString(br.ReadBytes(8));
                    if (magic != "DREDMR01")
                        throw new InvalidDataException("Невірний формат пакету локалізації: " + magic);

                    UkPatchPayload p = new UkPatchPayload();
                    ushort vlen = br.ReadUInt16();
                    p.Version = Encoding.UTF8.GetString(br.ReadBytes(vlen));
                    p.TotalStrings = (int)br.ReadUInt32();

                    // Section 1: Font
                    uint flen = br.ReadUInt32();
                    p.FontData = br.ReadBytes((int)flen);

                    // Section 2: XML files
                    uint xcnt = br.ReadUInt32();
                    for (uint i = 0; i < xcnt; i++)
                    {
                        ushort rlen = br.ReadUInt16();
                        string rel = Encoding.UTF8.GetString(br.ReadBytes(rlen));
                        uint dlen = br.ReadUInt32();
                        byte[] data = br.ReadBytes((int)dlen);
                        p.XmlFiles.Add(new FileEntry { RelPath = rel, Data = data });
                    }

                    // Section 3: UI PNG files
                    uint pcnt = br.ReadUInt32();
                    for (uint i = 0; i < pcnt; i++)
                    {
                        ushort rlen = br.ReadUInt16();
                        string rel = Encoding.UTF8.GetString(br.ReadBytes(rlen));
                        uint dlen = br.ReadUInt32();
                        byte[] data = br.ReadBytes((int)dlen);
                        p.PngFiles.Add(new FileEntry { RelPath = rel, Data = data });
                    }

                    // Section 4: EXE delta patch
                    p.OrigExeSha256 = br.ReadBytes(32);
                    p.PatchedExeSha256 = br.ReadBytes(32);
                    p.OrigExeSize = br.ReadUInt32();
                    p.PatchedExeSize = br.ReadUInt32();
                    uint hcnt = br.ReadUInt32();
                    for (uint i = 0; i < hcnt; i++)
                    {
                        uint off = br.ReadUInt32();
                        uint dlen = br.ReadUInt32();
                        byte[] data = br.ReadBytes((int)dlen);
                        p.ExeHunks.Add(new ExeHunk { Offset = off, Data = data });
                    }

                    return p;
                }
            }
        }
    }

    // =========================================================================
    // Patch Engine: Auto-detect, Safe Backup, DLC-aware Install & Restore
    // =========================================================================

    internal enum InstallState
    {
        InvalidDirectory,
        NotInstalled,
        InstalledWithBackup,
        InstalledWithoutBackup
    }

    internal static class PatchEngine
    {
        public const string BackupFolderName = "_ukrainizer_backup";
        public const string DevBackupFolderName = @"localization_ua\backup";
        private const string MarkerFileName = "_ukrainizer_installed.txt";
        private const string ManifestFileName = "manifest.txt";

        public static bool IsValidGameDirectory(string dir)
        {
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
                return false;
            return File.Exists(Path.Combine(dir, "Dungeons of Dredmor.exe"))
                && File.Exists(Path.Combine(dir, @"game\itemDB.xml"))
                && File.Exists(Path.Combine(dir, @"fonts\Austin.ttf"));
        }

        public static bool IsGameRunning()
        {
            try
            {
                Process[] procs = Process.GetProcessesByName("Dungeons of Dredmor");
                return procs != null && procs.Length > 0;
            }
            catch { return false; }
        }

        private static byte[] ComputeSha256(byte[] data)
        {
            using (SHA256 sha = SHA256.Create())
                return sha.ComputeHash(data);
        }

        private static byte[] ComputeFileSha256(string path)
        {
            using (FileStream fs = File.OpenRead(path))
            using (SHA256 sha = SHA256.Create())
                return sha.ComputeHash(fs);
        }

        private static bool BytesEqual(byte[] a, byte[] b)
        {
            if (a == null || b == null || a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++)
                if (a[i] != b[i]) return false;
            return true;
        }

        private static string ToHex(byte[] b)
        {
            StringBuilder sb = new StringBuilder(b.Length * 2);
            for (int i = 0; i < b.Length; i++) sb.Append(b[i].ToString("X2"));
            return sb.ToString();
        }

        private static bool HasUkrainianTextInGame(string gameDir)
        {
            try
            {
                string textXml = Path.Combine(gameDir, @"game\text.xml");
                if (!File.Exists(textXml)) return false;
                string head = File.ReadAllText(textXml, Encoding.UTF8);
                int len = Math.Min(head.Length, 4096);
                for (int i = 0; i < len; i++)
                {
                    char c = head[i];
                    if (c >= '\u0400' && c <= '\u04FF') return true;
                }
            }
            catch { }
            return false;
        }

        public static bool HasValidBackup(string backupDir)
        {
            if (string.IsNullOrEmpty(backupDir) || !Directory.Exists(backupDir))
                return false;
            return File.Exists(Path.Combine(backupDir, "Dungeons of Dredmor.exe"))
                && File.Exists(Path.Combine(backupDir, @"fonts\Austin.ttf"))
                && File.Exists(Path.Combine(backupDir, @"game\itemDB.xml"));
        }

        public static string FindExistingBackupDir(string gameDir)
        {
            if (string.IsNullOrEmpty(gameDir)) return null;
            string own = Path.Combine(gameDir, BackupFolderName);
            if (HasValidBackup(own)) return own;
            string dev = Path.Combine(gameDir, DevBackupFolderName);
            if (HasValidBackup(dev)) return dev;
            return null;
        }

        public static InstallState GetInstallState(string gameDir)
        {
            if (!IsValidGameDirectory(gameDir))
                return InstallState.InvalidDirectory;

            bool installed = File.Exists(Path.Combine(gameDir, BackupFolderName, MarkerFileName))
                || HasUkrainianTextInGame(gameDir);

            if (!installed)
                return InstallState.NotInstalled;

            return (FindExistingBackupDir(gameDir) != null)
                ? InstallState.InstalledWithBackup
                : InstallState.InstalledWithoutBackup;
        }

        public static string AutoDetectGameDirectory()
        {
            List<string> candidates = new List<string>();

            // 1. Current directory / parent directories
            try
            {
                string cur = AppDomain.CurrentDomain.BaseDirectory;
                candidates.Add(cur);
                DirectoryInfo di = new DirectoryInfo(cur);
                for (int i = 0; i < 3 && di.Parent != null; i++)
                {
                    di = di.Parent;
                    candidates.Add(di.FullName);
                }
            }
            catch { }

            // 2. Steam libraries (registry + libraryfolders.vdf)
            try
            {
                List<string> steamRoots = GetSteamRoots();
                for (int i = 0; i < steamRoots.Count; i++)
                {
                    string sr = steamRoots[i];
                    candidates.Add(Path.Combine(sr, @"steamapps\common\Dungeons of Dredmor"));
                    string vdf = Path.Combine(sr, @"steamapps\libraryfolders.vdf");
                    if (File.Exists(vdf))
                    {
                        string content = File.ReadAllText(vdf, Encoding.UTF8);
                        MatchCollection mc = Regex.Matches(content, "\"path\"\\s+\"([^\"]+)\"", RegexOptions.IgnoreCase);
                        foreach (Match m in mc)
                        {
                            string lib = m.Groups[1].Value.Replace(@"\\", @"\");
                            candidates.Add(Path.Combine(lib, @"steamapps\common\Dungeons of Dredmor"));
                        }
                    }
                }
            }
            catch { }

            // 3. GOG Registry (Dungeons of Dredmor GOG ID 1207659102 / generic scan)
            try
            {
                string[] gogKeys = new string[]
                {
                    @"SOFTWARE\WOW6432Node\GOG.com\Games",
                    @"SOFTWARE\GOG.com\Games"
                };
                for (int k = 0; k < gogKeys.Length; k++)
                {
                    using (RegistryKey rk = Registry.LocalMachine.OpenSubKey(gogKeys[k]))
                    {
                        if (rk == null) continue;
                        string[] subs = rk.GetSubKeyNames();
                        for (int s = 0; s < subs.Length; s++)
                        {
                            using (RegistryKey g = rk.OpenSubKey(subs[s]))
                            {
                                if (g == null) continue;
                                string gname = g.GetValue("gameName") as string;
                                string gpath = g.GetValue("path") as string;
                                if (!string.IsNullOrEmpty(gname) && gname.IndexOf("Dredmor", StringComparison.OrdinalIgnoreCase) >= 0
                                    && !string.IsNullOrEmpty(gpath))
                                {
                                    candidates.Add(gpath);
                                }
                            }
                        }
                    }
                }
            }
            catch { }

            // 4. Common fallbacks across drives
            string[] drives = new string[] { "C", "D", "E", "F", "G" };
            string[] suffixes = new string[]
            {
                @":\Program Files (x86)\Steam\steamapps\common\Dungeons of Dredmor",
                @":\Program Files\Steam\steamapps\common\Dungeons of Dredmor",
                @":\SteamLibrary\steamapps\common\Dungeons of Dredmor",
                @":\Games\SteamLibrary\steamapps\common\Dungeons of Dredmor",
                @":\GOG Games\Dungeons of Dredmor",
                @":\Games\Dungeons of Dredmor"
            };
            for (int d = 0; d < drives.Length; d++)
                for (int s = 0; s < suffixes.Length; s++)
                    candidates.Add(drives[d] + suffixes[s]);

            for (int i = 0; i < candidates.Count; i++)
            {
                if (IsValidGameDirectory(candidates[i]))
                    return Path.GetFullPath(candidates[i]);
            }
            return "";
        }

        private static List<string> GetSteamRoots()
        {
            List<string> roots = new List<string>();
            try
            {
                using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam"))
                {
                    if (k != null)
                    {
                        string v = k.GetValue("SteamPath") as string;
                        if (!string.IsNullOrEmpty(v)) roots.Add(v.Replace('/', '\\'));
                    }
                }
            }
            catch { }
            try
            {
                using (RegistryKey k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\WOW6432Node\Valve\Steam"))
                {
                    if (k != null)
                    {
                        string v = k.GetValue("InstallPath") as string;
                        if (!string.IsNullOrEmpty(v)) roots.Add(v.Replace('/', '\\'));
                    }
                }
            }
            catch { }
            try
            {
                using (RegistryKey k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Valve\Steam"))
                {
                    if (k != null)
                    {
                        string v = k.GetValue("InstallPath") as string;
                        if (!string.IsNullOrEmpty(v)) roots.Add(v.Replace('/', '\\'));
                    }
                }
            }
            catch { }
            return roots;
        }

        private static bool IsApplicableToInstall(string gameDir, string relPath)
        {
            string norm = relPath.Replace('\\', '/');
            if (norm.StartsWith("expansion/", StringComparison.OrdinalIgnoreCase))
                return Directory.Exists(Path.Combine(gameDir, "expansion"));
            if (norm.StartsWith("expansion3/", StringComparison.OrdinalIgnoreCase))
                return Directory.Exists(Path.Combine(gameDir, "expansion3"));
            return true;
        }

        private static void BackupFileIfMissing(string srcRoot, string backupDir, string relPath, HashSet<string> manifest)
        {
            string winRel = relPath.Replace('/', '\\');
            string src = Path.Combine(srcRoot, winRel);
            string dst = Path.Combine(backupDir, winRel);
            if (!File.Exists(dst) && File.Exists(src))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(dst));
                File.Copy(src, dst, false);
            }
            if (File.Exists(dst))
                manifest.Add(winRel);
        }

        private static void ReplaceFileAtomic(string tmpPath, string dstPath)
        {
            if (File.Exists(dstPath))
            {
                string oldTmp = dstPath + ".ukold";
                if (File.Exists(oldTmp)) File.Delete(oldTmp);
                File.Move(dstPath, oldTmp);
                try
                {
                    File.Move(tmpPath, dstPath);
                    File.Delete(oldTmp);
                }
                catch
                {
                    if (!File.Exists(dstPath) && File.Exists(oldTmp))
                        File.Move(oldTmp, dstPath);
                    throw;
                }
            }
            else
            {
                File.Move(tmpPath, dstPath);
            }
        }

        public static void Install(string gameDir, Action<int, string> report)
        {
            if (!IsValidGameDirectory(gameDir))
                throw new DirectoryNotFoundException("У вказаній теці не знайдено файлів Dungeons of Dredmor (Dungeons of Dredmor.exe, game\\itemDB.xml, fonts\\Austin.ttf).");
            if (IsGameRunning())
                throw new InvalidOperationException("Гра Dungeons of Dredmor зараз запущена. Закрийте її перед встановленням.");

            report(2, "Завантаження пакету української локалізації...");
            UkPatchPayload payload = UkPatchPayload.LoadEmbedded();
            report(8, string.Format("Пакет v{0} завантажено ({1:N0} рядків, шрифт, {2} XML, {3} UI PNG, бінарний патч).",
                payload.Version, payload.TotalStrings, payload.XmlFiles.Count, payload.PngFiles.Count));

            bool hasRotdg = Directory.Exists(Path.Combine(gameDir, "expansion"));
            bool hasCotw = Directory.Exists(Path.Combine(gameDir, "expansion3"));
            report(10, string.Format("Виявлено вміст: Базова гра{0}{1}",
                hasRotdg ? " + Realm of the Diggle Gods" : "",
                hasCotw ? " + Conquest of the Wizardlands" : ""));

            // Step 1: Prepare untouched backup directory
            report(14, "Перевірка та створення резервної копії оригінальних файлів...");
            string backupDir = Path.Combine(gameDir, BackupFolderName);
            string backupSource = gameDir;
            InstallState state = GetInstallState(gameDir);

            if (!HasValidBackup(backupDir))
            {
                string devBak = Path.Combine(gameDir, DevBackupFolderName);
                if (state != InstallState.NotInstalled)
                {
                    if (HasValidBackup(devBak))
                    {
                        report(16, "Знайдено існуючий бекап (" + DevBackupFolderName + "), використовуємо його як джерело оригіналів...");
                        backupSource = devBak;
                    }
                    else
                    {
                        throw new InvalidOperationException(
                            "Схоже, гра вже містить українізовані файли, але резервну копію оригіналів не знайдено.\r\n" +
                            "Будь ласка, виконайте перевірку цілісності файлів у Steam / GOG, а потім запустіть інсталятор знову.");
                    }
                }
            }
            Directory.CreateDirectory(backupDir);

            HashSet<string> manifest = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            string manifestPath = Path.Combine(backupDir, ManifestFileName);
            if (File.Exists(manifestPath))
            {
                string[] existing = File.ReadAllLines(manifestPath, Encoding.UTF8);
                for (int i = 0; i < existing.Length; i++)
                    if (!string.IsNullOrWhiteSpace(existing[i])) manifest.Add(existing[i].Trim());
            }

            // Backup core font + exe
            BackupFileIfMissing(backupSource, backupDir, "fonts/Austin.ttf", manifest);
            BackupFileIfMissing(backupSource, backupDir, "Dungeons of Dredmor.exe", manifest);

            // Step 2: Install Font
            report(22, "1/4 Встановлення каліброваного українського шрифту fonts\\Austin.ttf...");
            string fontDst = Path.Combine(gameDir, @"fonts\Austin.ttf");
            Directory.CreateDirectory(Path.GetDirectoryName(fontDst));
            File.WriteAllBytes(fontDst, payload.FontData);
            report(28, "   [OK] Шрифт Austin.ttf оновлено (повна підтримка І, Ї, Є, Ґ без обрізання діакритики).");

            // Step 3: Install XML files
            report(32, "2/4 Встановлення локалізованих баз даних XML...");
            int xmlInstalled = 0;
            for (int i = 0; i < payload.XmlFiles.Count; i++)
            {
                FileEntry fe = payload.XmlFiles[i];
                if (!IsApplicableToInstall(gameDir, fe.RelPath)) continue;
                BackupFileIfMissing(backupSource, backupDir, fe.RelPath, manifest);
                string dst = Path.Combine(gameDir, fe.RelPath.Replace('/', '\\'));
                Directory.CreateDirectory(Path.GetDirectoryName(dst));
                File.WriteAllBytes(dst, fe.Data);
                xmlInstalled++;
            }
            report(52, string.Format("   [OK] Встановлено {0} локалізованих XML-файлів.", xmlInstalled));

            // Step 4: Install UI PNGs
            report(56, "3/4 Встановлення локалізованої графіки інтерфейсу (PNG)...");
            int pngInstalled = 0;
            for (int i = 0; i < payload.PngFiles.Count; i++)
            {
                FileEntry fe = payload.PngFiles[i];
                if (!IsApplicableToInstall(gameDir, fe.RelPath)) continue;
                BackupFileIfMissing(backupSource, backupDir, fe.RelPath, manifest);
                string dst = Path.Combine(gameDir, fe.RelPath.Replace('/', '\\'));
                Directory.CreateDirectory(Path.GetDirectoryName(dst));
                File.WriteAllBytes(dst, fe.Data);
                pngInstalled++;
                if (pngInstalled % 95 == 0)
                    report(56 + (pngInstalled * 24) / Math.Max(1, payload.PngFiles.Count),
                        string.Format("   Оновлено {0} графічних файлів...", pngInstalled));
            }
            report(82, string.Format("   [OK] Встановлено {0} локалізованих UI PNG-файлів.", pngInstalled));

            // Step 5: Binary delta patch for Dungeons of Dredmor.exe
            report(86, "4/4 Застосування бінарного дельта-патчу Dungeons of Dredmor.exe...");
            string exeBakPath = Path.Combine(backupDir, "Dungeons of Dredmor.exe");
            string exeDstPath = Path.Combine(gameDir, "Dungeons of Dredmor.exe");
            byte[] origExeBytes = File.ReadAllBytes(exeBakPath);
            byte[] origSha = ComputeSha256(origExeBytes);

            if (BytesEqual(origSha, payload.OrigExeSha256) && (uint)origExeBytes.Length == payload.OrigExeSize)
            {
                byte[] patchedBuf = new byte[payload.PatchedExeSize];
                Buffer.BlockCopy(origExeBytes, 0, patchedBuf, 0, origExeBytes.Length);
                for (int i = 0; i < payload.ExeHunks.Count; i++)
                {
                    ExeHunk h = payload.ExeHunks[i];
                    Buffer.BlockCopy(h.Data, 0, patchedBuf, (int)h.Offset, h.Data.Length);
                }
                byte[] resultSha = ComputeSha256(patchedBuf);
                if (!BytesEqual(resultSha, payload.PatchedExeSha256))
                    throw new InvalidOperationException("Помилка перевірки контрольної суми патченого Dungeons of Dredmor.exe.");

                string tmpExe = exeDstPath + ".uktmp";
                File.WriteAllBytes(tmpExe, patchedBuf);
                ReplaceFileAtomic(tmpExe, exeDstPath);
                report(96, "   [OK] Бінарний патч застосовано (884 рядки логу/UI/досягнень + виправлення вікон, введення й збережень, SHA-256 OK).");
            }
            else if (BytesEqual(origSha, payload.PatchedExeSha256))
            {
                report(96, "   [OK] Dungeons of Dredmor.exe уже має актуальний український патч.");
            }
            else
            {
                report(96, "   [УВАГА] Виявлено іншу версію Dungeons of Dredmor.exe (не Steam v1.1.4; SHA-256: " + ToHex(origSha).Substring(0, 12) + "...).");
                report(97, "   [УВАГА] Бінарний патч .exe пропущено задля безпеки; шрифт, усі XML та графіка встановлені!");
            }

            // Save backup manifest + install marker
            List<string> sortedManifest = new List<string>(manifest);
            sortedManifest.Sort(StringComparer.OrdinalIgnoreCase);
            File.WriteAllLines(manifestPath, sortedManifest.ToArray(), Encoding.UTF8);
            File.WriteAllText(Path.Combine(backupDir, MarkerFileName),
                "Dungeons of Dredmor Ukrainian Localization v" + payload.Version + "\r\nInstalled: " + DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"),
                Encoding.UTF8);

            report(100, "Готово! Українізатор Dungeons of Dredmor (v" + payload.Version + ") успішно встановлено!");
        }

        public static void Restore(string gameDir, Action<int, string> report)
        {
            if (!IsValidGameDirectory(gameDir))
                throw new DirectoryNotFoundException("У вказаній теці не знайдено файлів Dungeons of Dredmor.");
            if (IsGameRunning())
                throw new InvalidOperationException("Гра Dungeons of Dredmor зараз запущена. Закрийте її перед відновленням.");

            string backupDir = FindExistingBackupDir(gameDir);
            if (backupDir == null)
                throw new DirectoryNotFoundException("Резервну копію оригінальних файлів не знайдено. Скористайтеся перевіркою цілісності файлів у Steam / GOG.");

            report(10, "Відновлення оригінальних файлів із " + backupDir + "...");
            List<string> filesToRestore = new List<string>();
            string manifestPath = Path.Combine(backupDir, ManifestFileName);

            if (File.Exists(manifestPath))
            {
                string[] lines = File.ReadAllLines(manifestPath, Encoding.UTF8);
                for (int i = 0; i < lines.Length; i++)
                    if (!string.IsNullOrWhiteSpace(lines[i])) filesToRestore.Add(lines[i].Trim());
            }
            else
            {
                // Fallback: walk all files inside backup directory
                string[] all = Directory.GetFiles(backupDir, "*", SearchOption.AllDirectories);
                for (int i = 0; i < all.Length; i++)
                {
                    string rel = all[i].Substring(backupDir.Length).TrimStart('\\', '/');
                    if (rel.Equals(MarkerFileName, StringComparison.OrdinalIgnoreCase) || rel.Equals(ManifestFileName, StringComparison.OrdinalIgnoreCase))
                        continue;
                    filesToRestore.Add(rel);
                }
            }

            int restored = 0;
            for (int i = 0; i < filesToRestore.Count; i++)
            {
                string rel = filesToRestore[i];
                string src = Path.Combine(backupDir, rel);
                string dst = Path.Combine(gameDir, rel);
                if (File.Exists(src))
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(dst));
                    File.Copy(src, dst, true);
                    restored++;
                }
                if (restored % 100 == 0)
                    report(15 + (restored * 75) / Math.Max(1, filesToRestore.Count),
                        string.Format("   Відновлено {0} файлів...", restored));
            }
            report(94, string.Format("   [ВІДНОВЛЕНО] Усього {0} оригінальних файлів.", restored));

            string ownBak = Path.Combine(gameDir, BackupFolderName);
            if (string.Equals(Path.GetFullPath(backupDir), Path.GetFullPath(ownBak), StringComparison.OrdinalIgnoreCase))
            {
                try { Directory.Delete(ownBak, true); } catch { }
            }

            report(100, "Готово! Оригінальні файли Dungeons of Dredmor повністю відновлено.");
        }
    }

    // =========================================================================
    // Dark-Gold Dredmor WinForms GUI
    // =========================================================================

    internal sealed class MainForm : Form
    {
        private static readonly Color BgDark = Color.FromArgb(18, 16, 22);
        private static readonly Color BgCard = Color.FromArgb(27, 24, 34);
        private static readonly Color BorderSubtle = Color.FromArgb(62, 54, 72);
        private static readonly Color GoldAccent = Color.FromArgb(222, 178, 78);
        private static readonly Color GoldBright = Color.FromArgb(246, 212, 118);
        private static readonly Color CrimsonAccent = Color.FromArgb(156, 42, 42);
        private static readonly Color TextPrimary = Color.FromArgb(240, 236, 226);
        private static readonly Color TextMuted = Color.FromArgb(170, 166, 178);
        private static readonly Color StatusGreen = Color.FromArgb(92, 204, 126);
        private static readonly Color StatusAmber = Color.FromArgb(238, 188, 74);
        private static readonly Color StatusRed = Color.FromArgb(232, 92, 92);

        private TextBox _txtPath;
        private Button _btnBrowse;
        private Label _lblStatus;
        private ProgressBar _progress;
        private TextBox _txtLog;
        private Button _btnInstall;
        private Button _btnRestore;
        private Button _btnClose;
        private bool _busy;

        public MainForm()
        {
            Text = "Dungeons of Dredmor — Українізатор v1.1";
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            ClientSize = new Size(640, 524);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = BgDark;
            ForeColor = TextPrimary;
            Font = new Font("Segoe UI", 9.5f, FontStyle.Regular);

            try { Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location); }
            catch { }

            BuildUi();

            string detected = PatchEngine.AutoDetectGameDirectory();
            if (!string.IsNullOrEmpty(detected))
            {
                _txtPath.Text = detected;
                AppendLog("Автоматично знайдено теку гри: " + detected);
            }
            else
            {
                AppendLog("Автопошук не знайшов Dungeons of Dredmor. Оберіть теку з грою кнопкою «Огляд...».");
            }
            RefreshState();
        }

        private void BuildUi()
        {
            Panel header = new Panel();
            header.Dock = DockStyle.Top;
            header.Height = 92;
            header.Paint += delegate(object s, PaintEventArgs e)
            {
                Graphics g = e.Graphics;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (LinearGradientBrush br = new LinearGradientBrush(
                    header.ClientRectangle, Color.FromArgb(34, 22, 28), Color.FromArgb(18, 16, 22), 90f))
                {
                    g.FillRectangle(br, header.ClientRectangle);
                }
                using (SolidBrush bBlue = new SolidBrush(Color.FromArgb(0, 91, 187)))
                    g.FillRectangle(bBlue, 0, 0, header.Width / 2, 3);
                using (SolidBrush bYellow = new SolidBrush(Color.FromArgb(255, 213, 0)))
                    g.FillRectangle(bYellow, header.Width / 2, 0, header.Width - header.Width / 2, 3);
                using (Pen pGold = new Pen(Color.FromArgb(125, 222, 178, 78), 1f))
                    g.DrawLine(pGold, 0, header.Height - 1, header.Width, header.Height - 1);
            };
            Controls.Add(header);

            Label lblTitle = new Label();
            lblTitle.Text = "DUNGEONS OF DREDMOR — УКРАЇНІЗАТОР";
            lblTitle.Font = new Font("Georgia", 15f, FontStyle.Bold);
            lblTitle.ForeColor = GoldBright;
            lblTitle.BackColor = Color.Transparent;
            lblTitle.Location = new Point(22, 18);
            lblTitle.AutoSize = true;
            header.Controls.Add(lblTitle);

            Label lblSub = new Label();
            lblSub.Text = "v1.1 • 100% переклад (6 560 рядків + 2 DLC) • Шрифт • 378 UI-текстур • Лог та досягнення";
            lblSub.Font = new Font("Segoe UI", 8.8f, FontStyle.Regular);
            lblSub.ForeColor = TextMuted;
            lblSub.BackColor = Color.Transparent;
            lblSub.Location = new Point(24, 54);
            lblSub.AutoSize = true;
            header.Controls.Add(lblSub);

            Panel pathCard = CreateCard(22, 108, 596, 94);
            Controls.Add(pathCard);

            Label lblPathCap = new Label();
            lblPathCap.Text = "Тека встановлення Dungeons of Dredmor (Steam або GOG):";
            lblPathCap.ForeColor = TextPrimary;
            lblPathCap.Location = new Point(14, 12);
            lblPathCap.AutoSize = true;
            pathCard.Controls.Add(lblPathCap);

            _txtPath = new TextBox();
            _txtPath.Location = new Point(14, 36);
            _txtPath.Size = new Size(466, 26);
            _txtPath.BackColor = Color.FromArgb(14, 13, 18);
            _txtPath.ForeColor = TextPrimary;
            _txtPath.BorderStyle = BorderStyle.FixedSingle;
            _txtPath.Font = new Font("Segoe UI", 9.5f);
            _txtPath.TextChanged += delegate { RefreshState(); };
            pathCard.Controls.Add(_txtPath);

            _btnBrowse = CreateFlatButton("Огляд...", Color.FromArgb(52, 48, 66), TextPrimary);
            _btnBrowse.Location = new Point(488, 35);
            _btnBrowse.Size = new Size(94, 28);
            _btnBrowse.Click += OnBrowseClick;
            pathCard.Controls.Add(_btnBrowse);

            _lblStatus = new Label();
            _lblStatus.Location = new Point(14, 68);
            _lblStatus.Size = new Size(568, 20);
            _lblStatus.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
            pathCard.Controls.Add(_lblStatus);

            Panel tipCard = CreateCard(22, 212, 596, 62);
            Controls.Add(tipCard);

            Label lblTip = new Label();
            lblTip.Text =
                "Локалізація активується одразу після встановлення — просто запустіть гру!\r\n" +
                "Підтримує базову гру та DLC (Diggle Gods / Wizardlands). Бекап: _ukrainizer_backup.";
            lblTip.ForeColor = TextMuted;
            lblTip.Font = new Font("Segoe UI", 8.8f);
            lblTip.Location = new Point(14, 10);
            lblTip.Size = new Size(568, 44);
            tipCard.Controls.Add(lblTip);

            _progress = new ProgressBar();
            _progress.Location = new Point(22, 286);
            _progress.Size = new Size(596, 18);
            _progress.Minimum = 0;
            _progress.Maximum = 100;
            _progress.Style = ProgressBarStyle.Continuous;
            Controls.Add(_progress);

            _txtLog = new TextBox();
            _txtLog.Location = new Point(22, 314);
            _txtLog.Size = new Size(596, 134);
            _txtLog.Multiline = true;
            _txtLog.ReadOnly = true;
            _txtLog.ScrollBars = ScrollBars.Vertical;
            _txtLog.BackColor = Color.FromArgb(12, 11, 16);
            _txtLog.ForeColor = Color.FromArgb(212, 210, 222);
            _txtLog.BorderStyle = BorderStyle.FixedSingle;
            _txtLog.Font = new Font("Consolas", 8.8f);
            Controls.Add(_txtLog);

            _btnInstall = CreateFlatButton("Встановити українізатор", GoldAccent, Color.FromArgb(18, 14, 10));
            _btnInstall.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            _btnInstall.Location = new Point(22, 462);
            _btnInstall.Size = new Size(256, 40);
            _btnInstall.Click += OnInstallClick;
            Controls.Add(_btnInstall);

            _btnRestore = CreateFlatButton("Відновити оригінал", CrimsonAccent, TextPrimary);
            _btnRestore.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
            _btnRestore.Location = new Point(290, 462);
            _btnRestore.Size = new Size(204, 40);
            _btnRestore.Click += OnRestoreClick;
            Controls.Add(_btnRestore);

            _btnClose = CreateFlatButton("Закрити", Color.FromArgb(46, 44, 58), TextPrimary);
            _btnClose.Location = new Point(506, 462);
            _btnClose.Size = new Size(112, 40);
            _btnClose.Click += delegate { Close(); };
            Controls.Add(_btnClose);
        }

        private Panel CreateCard(int x, int y, int w, int h)
        {
            Panel p = new Panel();
            p.Location = new Point(x, y);
            p.Size = new Size(w, h);
            p.BackColor = BgCard;
            p.Paint += delegate(object s, PaintEventArgs e)
            {
                using (Pen pen = new Pen(BorderSubtle, 1f))
                    e.Graphics.DrawRectangle(pen, 0, 0, p.Width - 1, p.Height - 1);
            };
            return p;
        }

        private Button CreateFlatButton(string text, Color bg, Color fg)
        {
            Button b = new Button();
            b.Text = text;
            b.BackColor = bg;
            b.ForeColor = fg;
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 0;
            b.Cursor = Cursors.Hand;
            return b;
        }

        private void OnBrowseClick(object sender, EventArgs e)
        {
            using (FolderBrowserDialog dlg = new FolderBrowserDialog())
            {
                dlg.Description = "Оберіть кореневу теку Dungeons of Dredmor (де лежить Dungeons of Dredmor.exe)";
                if (Directory.Exists(_txtPath.Text))
                    dlg.SelectedPath = _txtPath.Text;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                    _txtPath.Text = dlg.SelectedPath;
            }
        }

        private void RefreshState()
        {
            if (_busy) return;
            string dir = _txtPath.Text.Trim();
            InstallState st = PatchEngine.GetInstallState(dir);
            switch (st)
            {
                case InstallState.InvalidDirectory:
                    _lblStatus.Text = "● Теку гри не знайдено (оберіть теку з Dungeons of Dredmor.exe)";
                    _lblStatus.ForeColor = StatusRed;
                    _btnInstall.Enabled = false;
                    _btnInstall.Text = "Встановити українізатор";
                    _btnRestore.Enabled = false;
                    break;
                case InstallState.NotInstalled:
                    _lblStatus.Text = "● Оригінальна гра готова до встановлення українізатора";
                    _lblStatus.ForeColor = StatusAmber;
                    _btnInstall.Enabled = true;
                    _btnInstall.Text = "Встановити українізатор";
                    _btnRestore.Enabled = (PatchEngine.FindExistingBackupDir(dir) != null);
                    break;
                case InstallState.InstalledWithBackup:
                    _lblStatus.Text = "● Українізатор уже встановлено (резервну копію оригіналів збережено)";
                    _lblStatus.ForeColor = StatusGreen;
                    _btnInstall.Enabled = true;
                    _btnInstall.Text = "Оновити / Перевстановити";
                    _btnRestore.Enabled = true;
                    break;
                case InstallState.InstalledWithoutBackup:
                    _lblStatus.Text = "● Виявлено змінені файли без бекапу (перевірте цілісність у Steam/GOG)";
                    _lblStatus.ForeColor = StatusRed;
                    _btnInstall.Enabled = false;
                    _btnInstall.Text = "Встановити українізатор";
                    _btnRestore.Enabled = false;
                    break;
            }
        }

        private void SetBusy(bool busy)
        {
            _busy = busy;
            _txtPath.Enabled = !busy;
            _btnBrowse.Enabled = !busy;
            _btnInstall.Enabled = !busy;
            _btnRestore.Enabled = !busy;
            _btnClose.Enabled = !busy;
        }

        private void AppendLog(string line)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<string>(AppendLog), line);
                return;
            }
            if (_txtLog.TextLength > 0) _txtLog.AppendText("\r\n");
            _txtLog.AppendText(line);
        }

        private void ReportProgress(int pct, string msg)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<int, string>(ReportProgress), pct, msg);
                return;
            }
            if (pct >= 0 && pct <= 100) _progress.Value = pct;
            if (!string.IsNullOrEmpty(msg)) AppendLog(msg);
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string dir = _txtPath.Text.Trim();
            SetBusy(true);
            _progress.Value = 0;
            _txtLog.Clear();
            AppendLog("Початок встановлення в: " + dir);

            Thread t = new Thread(delegate()
            {
                try
                {
                    PatchEngine.Install(dir, ReportProgress);
                    BeginInvoke(new Action(delegate()
                    {
                        SetBusy(false);
                        RefreshState();
                        MessageBox.Show(this,
                            "Українізатор Dungeons of Dredmor успішно встановлено!\r\n\r\n" +
                            "Просто запускайте гру — українська мова активна автоматично.\r\n" +
                            "Оригінальні файли збережено у теці _ukrainizer_backup.\r\n\r\n" +
                            "Щасливої мандрівки підземеллями!",
                            "Встановлення завершено",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Information);
                    }));
                }
                catch (Exception ex)
                {
                    BeginInvoke(new Action(delegate()
                    {
                        AppendLog("[ПОМИЛКА] " + ex.Message);
                        SetBusy(false);
                        RefreshState();
                        MessageBox.Show(this,
                            "Не вдалося встановити українізатор:\r\n\r\n" + ex.Message,
                            "Помилка встановлення",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Error);
                    }));
                }
            });
            t.IsBackground = true;
            t.Start();
        }

        private void OnRestoreClick(object sender, EventArgs e)
        {
            DialogResult dr = MessageBox.Show(this,
                "Відновити оригінальні файли Dungeons of Dredmor та видалити українізатор?",
                "Підтвердження відновлення",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Question);
            if (dr != DialogResult.Yes) return;

            string dir = _txtPath.Text.Trim();
            SetBusy(true);
            _progress.Value = 0;
            _txtLog.Clear();
            AppendLog("Початок відновлення оригіналів у: " + dir);

            Thread t = new Thread(delegate()
            {
                try
                {
                    PatchEngine.Restore(dir, ReportProgress);
                    BeginInvoke(new Action(delegate()
                    {
                        SetBusy(false);
                        RefreshState();
                        MessageBox.Show(this,
                            "Оригінальні файли Dungeons of Dredmor повністю відновлено.",
                            "Відновлення завершено",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Information);
                    }));
                }
                catch (Exception ex)
                {
                    BeginInvoke(new Action(delegate()
                    {
                        AppendLog("[ПОМИЛКА] " + ex.Message);
                        SetBusy(false);
                        RefreshState();
                        MessageBox.Show(this,
                            "Не вдалося відновити оригінали:\r\n\r\n" + ex.Message,
                            "Помилка відновлення",
                            MessageBoxButtons.OK,
                            MessageBoxIcon.Error);
                    }));
                }
            });
            t.IsBackground = true;
            t.Start();
        }
    }

    // =========================================================================
    // Entry Point: Dual GUI + Silent CLI (LBK Launcher / Steam Deck Friendly)
    // =========================================================================

    internal static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [DllImport("kernel32.dll")]
        private static extern bool AttachConsole(int dwProcessId);

        [STAThread]
        private static int Main(string[] args)
        {
            if (args != null && args.Length > 0)
                return RunCli(args);

            try { SetProcessDPIAware(); } catch { }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
            return 0;
        }

        private static int RunCli(string[] args)
        {
            AttachConsole(-1);
            try { Console.OutputEncoding = Encoding.UTF8; } catch { }

            string mode = "";
            string gameDir = "";
            bool silent = false;

            for (int i = 0; i < args.Length; i++)
            {
                string a = args[i];
                string low = a.ToLowerInvariant();
                if (low == "--install" || low == "-i" || low == "/install")
                    mode = "install";
                else if (low == "--restore" || low == "--uninstall" || low == "-r" || low == "/uninstall")
                    mode = "restore";
                else if (low == "--status" || low == "-s")
                    mode = "status";
                else if (low == "--silent" || low == "/s" || low == "/verysilent" || low == "/quiet")
                    silent = true;
                else if (low.StartsWith("/d=") || low.StartsWith("--dir="))
                    gameDir = a.Substring(a.IndexOf('=') + 1).Trim('"');
                else if (low == "--help" || low == "-h" || low == "/?")
                {
                    PrintUsage();
                    return 0;
                }
                else if (!a.StartsWith("-") && !a.StartsWith("/") && string.IsNullOrEmpty(gameDir))
                    gameDir = a.Trim('"');
            }

            if (string.IsNullOrEmpty(mode) && silent)
                mode = "install";

            if (string.IsNullOrEmpty(mode))
            {
                PrintUsage();
                return 1;
            }

            if (string.IsNullOrEmpty(gameDir))
                gameDir = PatchEngine.AutoDetectGameDirectory();

            Action<int, string> reporter = delegate(int pct, string msg)
            {
                if (!string.IsNullOrEmpty(msg))
                    Console.WriteLine(string.Format("[{0,3}%] {1}", pct, msg));
            };

            try
            {
                if (mode == "status")
                {
                    InstallState st = PatchEngine.GetInstallState(gameDir);
                    Console.WriteLine("GameDir: " + gameDir);
                    Console.WriteLine("State  : " + st.ToString());
                    return (st == InstallState.InvalidDirectory) ? 2 : 0;
                }
                else if (mode == "install")
                {
                    PatchEngine.Install(gameDir, reporter);
                    return 0;
                }
                else if (mode == "restore")
                {
                    PatchEngine.Restore(gameDir, reporter);
                    return 0;
                }
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine("[ERROR] " + ex.Message);
                return 1;
            }
            return 0;
        }

        private static void PrintUsage()
        {
            Console.WriteLine("Dungeons of Dredmor — Українізатор v1.1");
            Console.WriteLine("Використання:");
            Console.WriteLine("  Dredmor_UK_Installer_v1.1.exe                                         — графічний режим (GUI)");
            Console.WriteLine("  Dredmor_UK_Installer_v1.1.exe --install \"<шлях_до_гри>\"               — встановити з CLI");
            Console.WriteLine("  Dredmor_UK_Installer_v1.1.exe --restore \"<шлях_до_гри>\"               — відновити оригінал");
            Console.WriteLine("  Dredmor_UK_Installer_v1.1.exe --status  \"<шлях_до_гри>\"               — перевірити стан");
            Console.WriteLine("  Dredmor_UK_Installer_v1.1.exe /S /D=\"<шлях_до_гри>\"                   — тихе встановлення (лаунчери)");
        }
    }
}

// What of a material belongs to the game's drawn look: what is read, and by name what is left out and why.
//
// A material of the game has some 500 values. Those in Read() change the picture. All others are in LeftOut, each with its reason and
// with the value at which it does nothing. Who is taken out of the game is held against both: what neither knows, and what is left out
// though it would do something, is named in the tool's output.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using AnimeStudio;

sealed partial class DrawnLook
{
    const int Stuffs = 5;

    public Texture2D Normals, MadeOf, Finish, ShinesWhere;
    float[] shines = new float[3], edge = new float[3];
    bool edgeIsOwn;
    public Texture2D[] Matcaps = new Texture2D[Stuffs];
    uint skin, glows, matcapsPainted;
    float[] whole;                        // bumps ... line_back in src/character.h
    readonly List<byte[]> stuffs = new();

    public IEnumerable<Texture2D> Textures => new[] { Normals, MadeOf, Finish, ShinesWhere }.Concat(Matcaps).Append(faceMap).Append(eyeColours).Where(t => t != null);

    public bool IsFace => way == 2;

    // What has the drawn look has all three beside its colours. Faces and eyes, which are drawn in other ways, have not (FaceLook.cs).
    public static bool Has(Func<string, bool> hasTexture) => hasTexture("_LightTex") && hasTexture("_OtherDataTex") && hasTexture("_OtherDataTex2");

    // The game has each value once for each stuff: _ShadowColor, _ShadowColor2 to _ShadowColor5.
    static string Nth(string key, int stuff) => stuff == 0 ? key : key + (stuff + 1);

    static readonly HashSet<string> used = new();

    public static DrawnLook Read(Material m, Func<string, Texture2D> texture, Func<string, bool> hasTexture, string on)
    {
        var values = new Values(m);
        float Number(string key) => values.Number(key);
        float[] Colour(string key, bool asLight) => values.Colour(key, asLight);
        Texture2D Picture(string key)
        {
            used.Add(key);
            return texture(key);
        }

        var look = new DrawnLook { Normals = Picture("_LightTex"), MadeOf = Picture("_OtherDataTex"), Finish = Picture("_OtherDataTex2") };
        look.skin = (uint)Math.Clamp(Number("_SkinMatId"), 0, Stuffs);
        look.fades = Number("_RenderType") == 2 ? 1u : 0;  // the game's program for hair
        look.glows = Number("_Emission") >= .5f ? 1u : 0;
        look.matcapsPainted = Number("_UseMatCapMask") >= .5f ? 1u : 0;
        look.whole = new[]
        {
            Number("_BumpScale"), Number("_Metallic"), Number("_Glossiness"), Number("_SpecIntensity"),
            Number("_Outline") >= .5f ? Number("_OutlineWidth") * Number("_OutlineWidthUIAdjustment") : 0, Number("_MaxOutlineZOffset"),
        };
        // An effect switches both on for a while, but a few materials have them for good. Only the simplest kind is drawn: still, by the red of the mask, times
        // the colours; and an edge that is the same all over.
        foreach (var key in new[] { "_SecondaryEmission", "_OverrideRimGlow" }) used.Add(key);
        void NotKnown(string what) => Console.WriteLine($"  {m.m_Name} on {on}: left out though it is on: {what}, which is not of the kind that is known");
        if (values.Value("_SecondaryEmission") >= .5f)
        {
            if (hasTexture("_SecondaryEmissionTex") || !hasTexture("_SecondaryEmissionMaskTex") || values.Value("_MultiplyAlbedo") != 1
                || new[] { "_SecondaryEmissionMaskChannel", "_UseInvSecondaryEmissionMask", "_SecondaryEmissionUseUV2" }.Any(k => values.Value(k) != 0)) NotKnown("_SecondaryEmission");
            else (look.ShinesWhere, look.shines) = (Picture("_SecondaryEmissionMaskTex"), Colour("_SecondaryEmissionColor", true));
        }
        if (values.Value("_OverrideRimGlow") >= .5f)
        {
            if (hasTexture("_OverrideRimGlowTexFX") || values.Value("_OverrideRimGlowMode") != 0) NotKnown("_OverrideRimGlow");
            else (look.edgeIsOwn, look.edge) = (true, Colour("_OverrideRimGlowColor", true));
        }
        for (int i = 0; i < Stuffs; i++)
        {
            used.Add(Nth("_MatCapTex", i));
            if (Number("_MatCap") >= .5f && hasTexture(Nth("_MatCapTex", i))) look.Matcaps[i] = texture(Nth("_MatCapTex", i));
            float Own(string key) => Number(Nth(key, i));
            var row = new MemoryStream();
            var w = new BinaryWriter(row);
            void Row(float[] colour, object last)
            {
                foreach (float x in colour) w.Write(x);
                if (last is uint whole) w.Write(whole); else w.Write((float)last);
            }
            Row(Colour(Nth("_ShallowColor", i), false), Own("_AlbedoSmoothness"));
            Row(Colour(Nth("_ShadowColor", i), false), Own("_HighlightShape") > .5f ? 1u : 0u);
            Row(Colour(Nth("_SpecularColor", i), true), Own("_SpecularRange"));
            Row(Colour(Nth("_EmissionColor", i), true), Own("_ShapeSoftness"));
            Row(Colour(Nth("_OutlineColor", i), true), Own("_ToonSpecular") * Own("_ModelSize"));
            Row(Colour(Nth("_RimGlowLightColor", i), true), Own("_MatCapAlphaBurst"));
            Row(Colour(Nth("_UISunColor", i), true), Own("_MatCapColorBurst"));
            Row(Colour(Nth("_MatCapColorTint", i), false), (uint)Math.Clamp(Own("_MatCapBlendMode"), 0, 2));
            look.stuffs.Add(row.ToArray());
        }
        NameWhatIsMissed(m, on);
        return look;
    }

    // What stands behind a material's piece of texture in the file.
    public static void Write(BinaryWriter w, DrawnLook look, List<Texture2D> textures)
    {
        if (look == null)  // drawn as painted: the rest has no meaning then
        {
            w.Write(0);
            for (int i = 0; i < 3 + Stuffs; i++) w.Write(-1);
            w.Write(new byte[(3 + 6 + Stuffs * 32) * 4]);
            w.Write(-1);
            w.Write(-1);
            w.Write(new byte[4 * 4]);
            w.Write(-1);
            w.Write(new byte[7 * 4]);
            return;
        }
        w.Write(look.way);
        foreach (var t in new[] { look.Normals, look.MadeOf, look.Finish }.Concat(look.Matcaps)) w.Write(t == null ? -1 : textures.IndexOf(t));
        w.Write(look.skin);
        w.Write(look.glows);
        w.Write(look.matcapsPainted);
        foreach (float x in look.whole) w.Write(x);
        foreach (var stuff in look.stuffs) w.Write(stuff);
        foreach (var t in new[] { look.faceMap, look.eyeColours }) w.Write(t == null ? -1 : textures.IndexOf(t));
        foreach (float x in look.noseLine) w.Write(x);
        w.Write(look.fades);
        w.Write(look.showsThrough);
        w.Write(look.ShinesWhere == null ? -1 : textures.IndexOf(look.ShinesWhere));
        foreach (float x in look.shines) w.Write(x);
        w.Write(look.edgeIsOwn ? 1 : 0);
        foreach (float x in look.edge) w.Write(x);
    }

    // ---- What is left out ----

    // Names as patterns, in which a number at the end stands for any stuff. Off: the value at which it does nothing; null if what it is makes no difference.
    static readonly (string Names, float? Off, string Why)[] LeftOut =
    {
        // It would change the picture, and is not there yet or is somebody else's to say.
        ("_MatCapRefract#", 0, "gems that bend what is behind them: on for one stuff of Moonlit's skirt, belt and boots alone"),
        ("_MatCap[UV]Speed#", 0, "a matcap that moves"),
        ("_RefractParam#|_RefractDepth#", null, "how gems bend what is behind them; counts only with _MatCapRefract"),
        ("_SymmetryUV", 0, "a second half of the texture's coordinates for mirrored clothes"),
        ("_SpecialWeaponEmission", 0, "a glow for weapons: off for Sunbringer, her clothes and her lance"),
        ("_EnableBlush", 0, "a blush laid on the face: off for her, without a texture"),
        ("_MultiplyGI", 0, "light of the streets by which a colour is multiplied"),
        ("_UseOverlayTex|_ScreenImage|_OverrideOutline|_OutlineFX|_MatCapFX|_PropertyType", 0, "what an effect switches on for a while"),
        ("_Override|_Override2Tone|_OverrideMainLight|_Transition|_Dither|_AlphaClip|_ClipPlane|_ClipPlaneXZ|_UseClipPlane|_VertexStretch|_Glitch|_UseChannelMixer|_ColorBlocks|_HardLight|_SoftLight", 0, "what an effect switches on for a while"),
        ("_ReceiveShadows|_ReceiveAddShadows|_CastUIShadow|_PerObjectShadow.*|_Shadow(NormalBias|ZOffset|ZOffsetWholeMesh|Cull|DitherOff)|_ShadowmapSmoothness", null, "the shadow she casts, which belongs to the stage's light"),

        // The game's program for menus has it and does nothing with it, or only the one for the streets has it.
        ("_MatCapTexID#", null, "a number the running game gives; the matcap itself is read"),
        ("_MatCapParams#|_MatCapReractParams#", null, "the same numbers as _MatCapColorBurst and the like, packed again"),
        ("_MatCap(Tex|ColorTint|AlphaBurst|ColorBurst|BlendMode|Refract|USpeed|VSpeed)Fallback|_RefractParamFallback|_RefractDepthFallback", null, "for a graphics card without arrays of textures"),
        ("_MatCap2DArray|_MatCapId", null, "where the running game puts the matcaps"),
        ("_RimGlowShadowColor#|_RimGlowColor|_RimGlow", null, "no program of hers for menus uses it"),
        ("_(Shallow|Shadow)FadeColor#|_ShadowColorFadeByZ|_UseShadowFadeMask|_DiffuseFade#", null, "shadows in the streets only"),
        ("_FrontColor#|_SssColor#|_SssWidth#|_BrightMultiplier#|_LocalIndirectColor#|_VolumeLutScale#|_Shape(Fresnel)(Offset|Scale)#|_Silk.*|_Anisotropy", null, "light in the streets only"),
        ("_AO.*|_DarkAOScale|_AmbientColor.*|_AdditionalLightIntensity|_ColorCorrectionIntensity|_SpecSocket.*|_HairMatId2?", null, "light in the streets only"),
        ("_MaterialNum|_TabSelection|_CharacterSimplify|_LayerIDColor|_LightDirectionFromCamera|_CameraToLightRadian|_ModelSize|_ShowPartID", null, "for the game's editor and its own housekeeping"),
        ("_ZTest|_ZTestPreZ|_ZWrite|_ZWritePreZ|_ZWriteOn|_ZOffset|_Surface|_.*Blend|_.*Stencil.*|_Cutoff|_CharacterRampTex|_RampTexParams.|_RampSource", null, "how the game's own passes are arranged; its ramp has no texture"),
        ("_ThreadMap", null, "threads seen from very near: empty"),
        ("_UseMatCapMask|_MultiplySrcColor|_WrapMode|_RigidAnimation|_Frame|_LastFrame|_Boundary(Min|Max)|_MatcapBrightnessAlpha|_NormalThreshold|_ReversePlaneXZ|_PlaneClipReverse", null, "for effects only"),
        ("_HeadMatrixWS2OS.|_CharacterMainLightData1?|_MainPunctualLightData|_PointPosition.*|_MiddlePointPosition|_DecolorizationContrast|_ColorOverrideAlbedo", null, "filled in by the running game"),

        // Of faces and eyes. None of the game's programs for them reads these.
        ("_FixNeck|_FixedLightDirection|_IterateOver|_LightMapUVFlip|_NoseLineScale|_NoseSpecularScale|_UseFaceShadowPoint|_FaceShadowPoint|_UseVertexMaterialID", null, "for the game's editor"),
        ("_DetailNormalMapScale|_GlossMapScale|_GlossyReflections|_Mode|_OcclusionStrength|_Parallax|_SmoothnessTextureChannel|_SpecularHighlights|_UVSec", null, "left over from the shader Unity gives to every new material"),
        ("_RenderType", null, "which of the game's programs a material has; read for what may be hair"),

        // These say what something of the above looks like while it is on.
        ("_SpecialWeapon(Emission|Merge).+|_Blush.+", null, "goes with _SpecialWeaponEmission and _EnableBlush"),
        ("_FxUVDitherValue|_FxTransparentValue", null, "how an effect fades; the running game sets it"),
        ("_Override.+|_Fresnel(Color|Width|Flashing|MaskWidth)|_DetailColor|_(Outline(Color|Width)|MatCap.*)F[Xx]|_OverrideRimGlowTexFX", null, "goes with _Override, _OutlineFX or _MatCapFX"),
        ("_SecondaryEmission.+|_UseInvSecondaryEmissionMask|_Screen.+|_MaskRChannelUVSpeed|_MaskTexFactor|_Blink.*|_Line.+|_Block.+|_NoiseScale|_[RGB]Shift|_OverlayTexScale", null, "goes with _SecondaryEmission, _ScreenImage and _UseOverlayTex"),
        ("_(Property|Abnormal).+|_Transition.+|_TransSpeed|_Dither.+|_UseDitherCenter|_CenterMinAlpha|_Stretch.+|_VertexOffset|_PlaneXZScale", null, "goes with _PropertyType, _Transition, _Dither and _VertexStretch"),
        ("_(Hard|Soft)Light.+|_[RGBA]ChannelColor.*|_ChannelMix.*|_Color[AB].*|_ShiftAngle.*|_Softness.*|_LerpPosition.*|_PointSpace.*|_LightSource.*|_MultiplyAlbedo.*|_Pow(Min|Max)|_IgnoreTimeScale|_MarkAs.*|_UseAlpha(FX)?", null, "goes with _Override2Tone, _HardLight and _UseChannelMixer"),
    };

    static readonly (Regex Names, float? Off)[] known = LeftOut.Select(x => (new Regex($"^(?:{x.Names.Replace("#", "[2-5]?")})$"), x.Off)).ToArray();

    // _Cull, _DoubleSided and _Color are read for every look, in Program.cs.
    static readonly HashSet<string> ReadElsewhere = new() { "_MainTex", "_Cull", "_DoubleSided", "_Color" };

    static void NameWhatIsMissed(Material m, string on)
    {
        var all = m.m_SavedProperties;
        var values = all.m_Floats.Select(x => (x.Key, Value: (float?)x.Value)).Concat(all.m_Colors.Select(x => (x.Key, (float?)null)))
            .Concat(all.m_TexEnvs.Where(x => !x.Value.m_Texture.IsNull).Select(x => (x.Key, (float?)null))).Where(x => !used.Contains(x.Key) && !ReadElsewhere.Contains(x.Key));
        var (unknown, inUse) = (new List<string>(), new List<string>());
        foreach (var (key, value) in values)
        {
            var rule = known.FirstOrDefault(x => x.Names.IsMatch(key));
            if (rule.Names == null) unknown.Add(key);
            else if (rule.Off != null && value != null && value != rule.Off) inUse.Add($"{key} {value}");
        }
        if (unknown.Count > 0) Console.WriteLine($"  {m.m_Name} on {on}: not known, so not drawn: {string.Join(", ", unknown)}");
        if (inUse.Count > 0) Console.WriteLine($"  {m.m_Name} on {on}: left out though it is on: {string.Join(", ", inUse)}");
    }
}

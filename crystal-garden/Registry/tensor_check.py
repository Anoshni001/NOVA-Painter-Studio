"""From AUTOMATIC1111 networks.py and NOVA PRE04 inspect_lora.py. See SOURCES_AND_LICENSES.md."""
import re
from safetensors import safe_open
re_digits = re.compile(r"\d+")
re_x_proj = re.compile(r"(.*)_([qkv]_proj)$")
re_compiled = {}

suffix_conversion = {
    "attentions": {},
    "resnets": {
        "conv1": "in_layers_2",
        "conv2": "out_layers_3",
        "norm1": "in_layers_0",
        "norm2": "out_layers_0",
        "time_emb_proj": "emb_layers_1",
        "conv_shortcut": "skip_connection",
    }
}


def convert_diffusers_name_to_compvis(key, is_sd2):
    def match(match_list, regex_text):
        regex = re_compiled.get(regex_text)
        if regex is None:
            regex = re.compile(regex_text)
            re_compiled[regex_text] = regex

        r = re.match(regex, key)
        if not r:
            return False

        match_list.clear()
        match_list.extend([int(x) if re.match(re_digits, x) else x for x in r.groups()])
        return True

    m = []

    if match(m, r"lora_unet_conv_in(.*)"):
        return f'diffusion_model_input_blocks_0_0{m[0]}'

    if match(m, r"lora_unet_conv_out(.*)"):
        return f'diffusion_model_out_2{m[0]}'

    if match(m, r"lora_unet_time_embedding_linear_(\d+)(.*)"):
        return f"diffusion_model_time_embed_{m[0] * 2 - 2}{m[1]}"

    if match(m, r"lora_unet_down_blocks_(\d+)_(attentions|resnets)_(\d+)_(.+)"):
        suffix = suffix_conversion.get(m[1], {}).get(m[3], m[3])
        return f"diffusion_model_input_blocks_{1 + m[0] * 3 + m[2]}_{1 if m[1] == 'attentions' else 0}_{suffix}"

    if match(m, r"lora_unet_mid_block_(attentions|resnets)_(\d+)_(.+)"):
        suffix = suffix_conversion.get(m[0], {}).get(m[2], m[2])
        return f"diffusion_model_middle_block_{1 if m[0] == 'attentions' else m[1] * 2}_{suffix}"

    if match(m, r"lora_unet_up_blocks_(\d+)_(attentions|resnets)_(\d+)_(.+)"):
        suffix = suffix_conversion.get(m[1], {}).get(m[3], m[3])
        return f"diffusion_model_output_blocks_{m[0] * 3 + m[2]}_{1 if m[1] == 'attentions' else 0}_{suffix}"

    if match(m, r"lora_unet_down_blocks_(\d+)_downsamplers_0_conv"):
        return f"diffusion_model_input_blocks_{3 + m[0] * 3}_0_op"

    if match(m, r"lora_unet_up_blocks_(\d+)_upsamplers_0_conv"):
        return f"diffusion_model_output_blocks_{2 + m[0] * 3}_{2 if m[0]>0 else 1}_conv"

    if match(m, r"lora_te_text_model_encoder_layers_(\d+)_(.+)"):
        if is_sd2:
            if 'mlp_fc1' in m[1]:
                return f"model_transformer_resblocks_{m[0]}_{m[1].replace('mlp_fc1', 'mlp_c_fc')}"
            elif 'mlp_fc2' in m[1]:
                return f"model_transformer_resblocks_{m[0]}_{m[1].replace('mlp_fc2', 'mlp_c_proj')}"
            else:
                return f"model_transformer_resblocks_{m[0]}_{m[1].replace('self_attn', 'attn')}"

        return f"transformer_text_model_encoder_layers_{m[0]}_{m[1]}"

    if match(m, r"lora_te2_text_model_encoder_layers_(\d+)_(.+)"):
        if 'mlp_fc1' in m[1]:
            return f"1_model_transformer_resblocks_{m[0]}_{m[1].replace('mlp_fc1', 'mlp_c_fc')}"
        elif 'mlp_fc2' in m[1]:
            return f"1_model_transformer_resblocks_{m[0]}_{m[1].replace('mlp_fc2', 'mlp_c_proj')}"
        else:
            return f"1_model_transformer_resblocks_{m[0]}_{m[1].replace('self_attn', 'attn')}"

    return key


_threads = None

def set_num_threads(count):
    global _threads
    _threads = count

def inspect(p,targets):
    import torch
    if _threads is not None and torch.get_num_threads() != _threads:
        torch.set_num_threads(_threads)
    row=dict(path=str(p),valid=False)
    try:
        tensors={};groups={};modules={};errors=[]
        with safe_open(str(p),framework='pt',device='cpu') as f:
            row['metadata']=f.metadata()
            for k in f.keys():
                t=f.get_tensor(k)
                tensors[k]=[list(t.shape),str(t.dtype)]
                if t.dtype not in (torch.float16,torch.float32,torch.bfloat16) or not torch.isfinite(t).all():errors.append(k)
                a,_,b=k.partition('.')
                groups.setdefault(a,{})[b]=list(t.shape)
        for a,g in groups.items():
            dest=convert_diffusers_name_to_compvis(a,False)
            if dest not in targets:dest=a.replace('lora_unet','diffusion_model')
            d=g.get('lora_down.weight',[]);u=g.get('lora_up.weight',[]);s=targets.get(dest,[])
            if not (set(g)<= {'lora_up.weight','lora_down.weight','alpha'} and g.get('alpha',[]) in ([],[1]) and len(d) in (2,4) and len(u) in (2,4) and d[0]==u[1]>0 and s[:2]==[u[0],d[1]] and (u[2:] or [1,1])==[1,1] and (d[2:] or [1,1])==(s[2:] or [1,1])):errors.append(a)
            modules[a]=dest
        row.update(tensors=tensors,targets=modules,errors=errors,valid=bool(groups) and not errors,ranks=sorted({g['lora_down.weight'][0] for g in groups.values() if g.get('lora_down.weight')}),architecture='SD15 LoRA' if groups and not errors else 'unknown or incompatible')
    except Exception as e:row['error']=repr(e)
    return row

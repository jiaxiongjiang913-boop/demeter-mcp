#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP;
use File::Path qw(make_path);
use File::Spec;
use POSIX qw(strftime);

my ($PRJ, $FEFF, $FIT_ROOT, $RECORD_INDEX, $ENOT_MIN, $ENOT_MAX, $RESTRAINT);

sub load_config {
    my ($arg) = @_;
    my $cfg;
    if ($arg && -f $arg && $arg =~ /\.json\z/i) {
        open my $fh, '<:utf8', $arg or die "Cannot read $arg: $!";
        local $/;
        $cfg = decode_json(<$fh>);
        close $fh;
    } elsif ($arg) {
        my $base = $arg;
        $cfg = {
            project_base => $base,
            prj_file     => File::Spec->catfile($base, 'data', 'MoOx.prj'),
            feff_inp     => File::Spec->catfile($base, 'results', 'Feff_aMoO3', 'feff.inp'),
            fit_root     => File::Spec->catfile($base, 'Fit'),
            record_index => 1,
            enot_min     => -10,
            enot_max     => 10,
        };
    } else {
        my $base = 'E:/XAFS/Hard-Line 17B/A-MoOx/260330/Mo';
        $cfg = {
            project_base => $base,
            prj_file     => File::Spec->catfile($base, 'data', 'MoOx.prj'),
            feff_inp     => File::Spec->catfile($base, 'results', 'Feff_aMoO3', 'feff.inp'),
            fit_root     => File::Spec->catfile($base, 'Fit'),
            record_index => 1,
            enot_min     => -10,
            enot_max     => 10,
        };
    }
    $PRJ          = $cfg->{prj_file};
    $FEFF         = $cfg->{feff_inp};
    $FIT_ROOT     = $cfg->{fit_root};
    $RECORD_INDEX = $cfg->{record_index} // 1;
    $ENOT_MIN     = $cfg->{enot_min}     // -10;
    $ENOT_MAX     = $cfg->{enot_max}     // 10;
    $RESTRAINT    = sprintf('1000*penalty(enot, %g, %g)', $ENOT_MIN, $ENOT_MAX);
}

sub next_fit_dir {
    my ($root) = @_;
    my $max = 0;
    opendir my $dh, $root or die "Cannot open $root: $!";
    while (my $ent = readdir $dh) {
        $max = $1 if $ent =~ /^Fit_(\d+)$/ && $1 > $max;
    }
    closedir $dh;
    my $num = $max + 1;
    my $dir = File::Spec->catfile($root, sprintf('Fit_%02d', $num));
    make_path($dir);
    make_path(File::Spec->catfile($dir, 'other'));
    return ($dir, $num);
}

sub run_fit {
    my ($label, $with_restraint) = @_;
    require Demeter;
    require Demeter::Atoms;
    require Demeter::Data;
    require Demeter::Data::Prj;
    require Demeter::Feff;
    require Demeter::ScatteringPath;
    require Demeter::GDS;
    require Demeter::Path;
    require Demeter::Fit;
    Demeter->set_mode(screen => 0, plotscreen => 0);

    my $prj  = Demeter::Data::Prj->new(file => $PRJ);
    my $data = $prj->record($RECORD_INDEX);
    die "No data in record $RECORD_INDEX" unless $data;
    $data->set(
        name => 'a-MoO3', fft_kmin => 2.5, fft_kmax => 13.0,
        fit_k1 => 0, fit_k2 => 1, fit_k3 => 0,
        bft_rmin => 1.0, bft_rmax => 2.5, fit_do_bkg => 0,
    );

    my $workspace = ($ENV{DOTDIR} // ($ENV{APPDATA} . '/demeter')) . '/mcp_feff_workspace';
    make_path($workspace) unless -d $workspace;

    my $feff = Demeter::Feff->new(file => $FEFF);
    $feff->set(workspace => $workspace, screen => 0);
    $feff->potph->pathfinder;
    my @sp = $feff->list_of_paths;
    die "Need at least 2 Feff paths" unless @sp >= 2;

    my @gds = (
        Demeter::GDS->new(gds => 'def', name => 'amp', mathexp => '0.90'),
        Demeter::GDS->new(gds => 'guess', name => 'enot', mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'cn_short', mathexp => '4'),
        Demeter::GDS->new(gds => 'guess', name => 'cn_long', mathexp => '2'),
        Demeter::GDS->new(gds => 'guess', name => 'delr_s', mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'delr_l', mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'sig2_s', mathexp => '0.005'),
        Demeter::GDS->new(gds => 'guess', name => 'sig2_l', mathexp => '0.008'),
    );
    push @gds, Demeter::GDS->new(gds => 'restrain', name => 'res_enot', mathexp => $RESTRAINT)
      if $with_restraint;

    my $ps = Demeter::Path->new(data => $data, sp => $sp[0],
        s02 => 'amp*cn_short/4', e0 => 'enot', delr => 'delr_s', sigma2 => 'sig2_s');
    my $pl = Demeter::Path->new(data => $data, sp => $sp[1],
        s02 => 'amp*cn_long/2', e0 => 'enot', delr => 'delr_l', sigma2 => 'sig2_l');

    my $fit = Demeter::Fit->new(gds => \@gds, data => [$data], paths => [$ps, $pl], name => $label);
    $fit->fit;

    my %vals;
    for my $g (@gds) {
        $vals{ $g->name } = {
            type    => $g->gds,
            value   => $g->bestfit + 0,
            error   => $g->error + 0,
            mathexp => $g->mathexp,
        };
    }

    return {
        case        => $label,
        fit         => $fit,
        gds         => \%vals,
        happiness   => $fit->happiness + 0,
        chi_square  => $fit->chi_square + 0,
        chi_reduced => $fit->chi_reduced + 0,
        r_factor    => $fit->r_factor + 0,
        n_idp       => $fit->n_idp + 0,
        n_varys     => $fit->n_varys + 0,
        report      => $fit->logtext,
        paths       => [
            { shell => 'Mo-O short', reff => $sp[0]->fuzzy + 0, degen => $sp[0]->n + 0 },
            { shell => 'Mo-O long',  reff => $sp[1]->fuzzy + 0, degen => $sp[1]->n + 0 },
        ],
    };
}

eval {
    load_config($ARGV[0]);

    my ($fit_dir, $fit_num) = next_fit_dir($FIT_ROOT);
    my $stamp = strftime('%Y-%m-%d %H:%M:%S', localtime);

    my $free = run_fit('free', 0);
    my $con  = run_fit('enot_constrained', 1);

    my $fpj_out = File::Spec->catfile($fit_dir, 'MoOx_2shell_enot10.fpj');
    $con->{fit}->serialize(file => $fpj_out);

    my $fpj_free = File::Spec->catfile($fit_dir, 'MoOx_2shell_unconstrained.fpj');
    $free->{fit}->serialize(file => $fpj_free);

    my $other_dir = File::Spec->catfile($fit_dir, 'other');
    my $demeter_txt = File::Spec->catfile($other_dir, 'a-MoO3_2shell_enot10_demeter_report.txt');
    open my $dfh, '>:raw', $demeter_txt or die $!;
    print {$dfh} "=== Constrained fit (Delta E0 $ENOT_MIN to $ENOT_MAX eV) ===\n\n";
    print {$dfh} $con->{report};
    print {$dfh} "\n\n=== Reference: unconstrained fit ===\n\n";
    print {$dfh} $free->{report};
    close $dfh;

    my $json_path = File::Spec->catfile($other_dir, 'a-MoO3_2shell_enot10_results.json');
    my $payload = {
        fit_folder    => $fit_dir,
        fit_number    => $fit_num,
        timestamp     => $stamp,
        sample        => 'a-MoO3 (amorphous MoO3)',
        prj_file      => $PRJ,
        feff_inp      => $FEFF,
        model         => '2-shell amorphous Mo-O (Feff_aMoO3)',
        restraint     => $RESTRAINT,
        enot_bounds   => { min => $ENOT_MIN + 0, max => $ENOT_MAX + 0 },
        fit_ranges    => { kmin => 2.5, kmax => 13.0, rmin => 1.0, rmax => 2.5, kweight => 2 },
        paths         => $con->{paths},
        constrained   => {
            happiness   => $con->{happiness},
            chi_square  => $con->{chi_square},
            chi_reduced => $con->{chi_reduced},
            r_factor    => $con->{r_factor},
            n_idp       => $con->{n_idp},
            n_varys     => $con->{n_varys},
            gds         => $con->{gds},
        },
        unconstrained => {
            happiness   => $free->{happiness},
            chi_square  => $free->{chi_square},
            chi_reduced => $free->{chi_reduced},
            r_factor    => $free->{r_factor},
            n_idp       => $free->{n_idp},
            n_varys     => $free->{n_varys},
            gds         => $free->{gds},
        },
        fpj               => $fpj_out,
        fpj_unconstrained => $fpj_free,
    };

    open my $jfh, '>:utf8', $json_path or die $!;
    print {$jfh} encode_json($payload);
    close $jfh;

    my $readme = File::Spec->catfile($other_dir, 'README.txt');
    open my $rfh, '>:utf8', $readme or die $!;
    print {$rfh} <<"README";
Fit batch: Fit_$fit_num
Generated: $stamp
Model: a-MoO3 2-shell amorphous Mo-O
Constraint: Delta E0 in [$ENOT_MIN, $ENOT_MAX] eV

Root (fpj + pdf):
  MoOx_2shell_enot10.fpj
  MoOx_2shell_unconstrained.fpj
  a-MoO3_2shell_enot10_report.pdf

other/:
  tex, json, demeter log, LaTeX aux
README
    close $rfh;

    print encode_json({
        ok        => JSON::PP::true,
        fit_dir   => $fit_dir,
        fit_num   => $fit_num,
        json      => $json_path,
        fpj       => $fpj_out,
        fpj_free  => $fpj_free,
    });
    exit 0;
};
if ($@) {
    print encode_json({ ok => JSON::PP::false, error => "$@" });
    exit 1;
}